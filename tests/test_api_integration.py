"""End-to-end API integration tests covering all clinical, ML, RAG, and isolation workflows."""

import io
import numpy as np
import pandas as pd


def _create_patient(client, patient_id: str, cancer_type: str, biomarker_val: str):
    return client.post(
        "/api/patients",
        json={
            "patient_id": patient_id,
            "age": 56,
            "sex": "Female" if cancer_type == "Breast" else "Male",
            "cancer_type": cancer_type,
            "diagnosis_date": "2025-01-15",
            "stage": "Stage II",
            "site": "Primary site",
            "histology": "Carcinoma",
            "symptoms": ["Fatigue"],
            "medical_history": ["None"],
            "biomarkers": {"MarkerX": biomarker_val},
            "is_synthetic": True,
        },
    )


def test_health_settings_and_patient_crud_endpoints(api_client):
    assert api_client.get("/api/health").status_code == 200
    assert api_client.get("/api/settings/system").status_code == 200
    assert api_client.get("/api/future-enhancements").status_code == 200

    # Create, duplicate conflict, get, list, update, delete
    res = _create_patient(api_client, "INT-PT-001", "Breast", "ER-Pos-90")
    assert res.status_code == 201
    assert res.json()["patient_id"] == "INT-PT-001"

    dup = _create_patient(api_client, "INT-PT-001", "Breast", "ER-Pos-90")
    assert dup.status_code == 409

    bad = _create_patient(api_client, "../bad", "Breast", "X")
    assert bad.status_code == 400

    listed = api_client.get("/api/patients", params={"cancer_type": "Breast"})
    assert listed.status_code == 200
    assert [p["patient_id"] for p in listed.json()] == ["INT-PT-001"]

    upd = api_client.put("/api/patients/INT-PT-001", json={"stage": "Stage IIIB"})
    assert upd.status_code == 200
    assert upd.json()["stage"] == "Stage IIIB"

    cm = api_client.get("/api/cancer-management")
    assert cm.status_code == 200
    breast_cat = next(c for c in cm.json()["categories"] if c["category"] == "Breast")
    assert breast_cat["count"] == 1

    dele = api_client.delete("/api/patients/INT-PT-001")
    assert dele.status_code == 204
    assert api_client.get("/api/patients/INT-PT-001").status_code == 404


def test_digital_twin_isolation_and_updates_via_api(api_client):
    assert _create_patient(api_client, "INT-ISO-A", "Breast", "ALPHA-ONLY-TAG").status_code == 201
    assert _create_patient(api_client, "INT-ISO-B", "Colon", "BETA-ONLY-TAG").status_code == 201

    upd = api_client.post(
        "/api/patients/INT-ISO-A/digital-twin/update",
        json={
            "stage": "Stage IIC",
            "new_biomarker": {"name": "PR", "value": "Positive (75%)", "date": "2025-02-01"},
            "new_observation": {"observation_type": "Lab: CEA", "value": "3.1", "unit": "ng/mL"},
            "new_treatment": {"event_date": "2025-02-05", "description": "Adjuvant therapy A"},
            "new_followup": {"followup_date": "2025-03-05", "description": "Follow-up A"},
        },
    )
    assert upd.status_code == 200
    twin_a = upd.json()
    assert twin_a["overview"]["stage"] == "Stage IIC"
    assert len(twin_a["clinical_profile"]["biomarkers"]) == 2
    assert len(twin_a["clinical_profile"]["observations_and_labs"]) == 1
    assert len(twin_a["treatment_and_followup"]["treatments"]) == 1

    twin_b = api_client.get("/api/patients/INT-ISO-B/digital-twin").json()
    assert twin_b["overview"]["stage"] == "Stage II"
    assert [b["value"] for b in twin_b["clinical_profile"]["biomarkers"]] == ["BETA-ONLY-TAG"]
    assert twin_b["clinical_profile"]["observations_and_labs"] == []
    assert twin_b["treatment_and_followup"]["treatments"] == []


def test_report_upload_processing_approval_and_isolation(api_client, monkeypatch):
    assert _create_patient(api_client, "INT-REP-A", "Oral", "HPV-Neg").status_code == 201
    assert _create_patient(api_client, "INT-REP-B", "Lung", "ALK-Neg").status_code == 201

    # Invalid file extension rejected
    bad_up = api_client.post(
        "/api/patients/INT-REP-A/reports",
        data={"report_type": "biopsy"},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_up.status_code == 400

    # Valid upload for Patient A
    up = api_client.post(
        "/api/patients/INT-REP-A/reports",
        data={"report_type": "pathology", "report_date": "2025-02-10"},
        files={"file": ("oral_path.pdf", b"%PDF-1.4\n%test\n", "application/pdf")},
    )
    assert up.status_code == 201
    report_id = up.json()["report_id"]

    # Preview file works
    preview = api_client.get(f"/api/reports/{report_id}/file")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("application/pdf")

    # Mock EasyOCR + BioBERT inside report_service for deterministic integration test
    monkeypatch.setattr(
        "app.services.report_service.run_easyocr",
        lambda _p: {
            "status": "success",
            "ocr_engine": "EasyOCR",
            "extracted_text": "Patient ID: INT-REP-A\nCancer category: Oral\nPD-L1: CPS 15\nHemoglobin: 13.1 g/dL",
            "pages_processed": 1,
            "mean_confidence": 0.93,
            "error": None,
        },
    )
    monkeypatch.setattr(
        "app.services.report_service.process_with_biobert",
        lambda _txt: {
            "status": "success",
            "biobert_model": "dmis-lab/biobert-base-cased-v1.2",
            "biobert_loaded": True,
            "biobert_meta": {"token_count": 32, "embedding_dim": 768},
            "error": None,
            "entities": [{"label": "BIOMARKER", "text": "PD-L1: CPS 15"}],
            "structured_data": {
                "detected_patient_id": "INT-REP-A",
                "report_date": "2025-02-10",
                "biomarkers": {"PD-L1": "CPS 15"},
                "labs": [{"test": "Hemoglobin", "value": "13.1", "unit": "g/dL"}],
            },
        },
    )

    proc = api_client.post(f"/api/reports/{report_id}/process")
    assert proc.status_code == 200
    assert proc.json()["processing_status"] == "processed"

    app_res = api_client.post(
        f"/api/reports/{report_id}/approve",
        json={
            "structured_data": proc.json()["extraction"]["structured_data"],
            "approval_status": "approved",
            "reviewed_by": "qa-clinician",
            "apply_to_digital_twin": True,
        },
    )
    assert app_res.status_code == 200
    assert app_res.json()["approval_status"] == "approved"

    # Patient A has the report and newly approved biomarker; Patient B has none
    assert len(api_client.get("/api/patients/INT-REP-A/reports").json()) == 1
    assert len(api_client.get("/api/patients/INT-REP-B/reports").json()) == 0
    twin_a = api_client.get("/api/patients/INT-REP-A/digital-twin").json()
    assert any(b["name"] == "PD-L1" for b in twin_a["clinical_profile"]["biomarkers"])


def test_monitoring_and_isolation_forest_anomalies_via_api(api_client):
    assert _create_patient(api_client, "INT-MON-A", "Lung", "EGFR-Pos").status_code == 201
    assert _create_patient(api_client, "INT-MON-B", "Breast", "ER-Pos").status_code == 201

    # Add normal readings for Patient B and normal + severe outlier for Patient A
    for day in range(1, 8):
        assert (
            api_client.post(
                "/api/patients/INT-MON-B/monitoring",
                json={
                    "timestamp": f"2025-02-0{day}T09:00:00",
                    "heart_rate": 72.0 + day % 2,
                    "spo2": 98.0,
                    "steps": 6200,
                    "activity_minutes": 42,
                },
            ).status_code
            == 201
        )
    for day in range(1, 6):
        assert (
            api_client.post(
                "/api/patients/INT-MON-A/monitoring",
                json={
                    "timestamp": f"2025-02-0{day}T09:00:00",
                    "heart_rate": 74.0,
                    "spo2": 97.5,
                    "steps": 5800,
                    "activity_minutes": 38,
                },
            ).status_code
            == 201
        )
    assert (
        api_client.post(
            "/api/patients/INT-MON-A/monitoring",
            json={
                "timestamp": "2025-02-06T09:00:00",
                "heart_rate": 152.0,
                "spo2": 84.0,
                "steps": 120,
                "activity_minutes": 1,
            },
        ).status_code
        == 201
    )

    # Non-existent patient check
    assert api_client.post("/api/patients/MISSING-999/anomalies/detect").status_code == 404

    det = api_client.post("/api/patients/INT-MON-A/anomalies/detect")
    assert det.status_code == 200
    body = det.json()
    assert body["total_scored"] == 13
    assert body["new_alerts_stored"] >= 1
    assert all(a["patient_id"] == "INT-MON-A" for a in body["alerts"])

    alert_id = body["alerts"][0]["alert_id"]
    ack = api_client.post(f"/api/anomalies/{alert_id}/acknowledge")
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True


def test_predictions_untrained_trained_and_shap_endpoints(api_client):
    assert _create_patient(api_client, "INT-ML-A", "Cervical", "HPV-16-Positive").status_code == 201

    # Untrained status & prediction checks
    st = api_client.get("/api/models/status").json()
    assert st["deepsurv"]["trained"] is False
    assert st["xgboost_recurrence"]["trained"] is False

    ds_un = api_client.post("/api/patients/INT-ML-A/predictions/survival")
    assert ds_un.status_code == 200
    assert ds_un.json()["prediction"]["status"] == "MODEL_NOT_TRAINED"
    assert ds_un.json()["shap"]["status"] == "MODEL_NOT_TRAINED"

    xgb_un = api_client.post("/api/patients/INT-ML-A/predictions/recurrence")
    assert xgb_un.status_code == 200
    assert xgb_un.json()["prediction"]["status"] == "MODEL_NOT_TRAINED"
    assert xgb_un.json()["shap"]["status"] == "MODEL_NOT_TRAINED"

    # Build cohort CSV in memory and train both models via API
    from app.ml.feature_engineering import FEATURE_NAMES

    rng = np.random.default_rng(7)
    n = 40
    df = pd.DataFrame({f: rng.uniform(1, 50, n) for f in FEATURE_NAMES})
    df["survival_time_days"] = rng.uniform(90, 1500, n)
    df["event_observed"] = rng.integers(0, 2, n)
    rec = rng.integers(0, 2, n)
    rec[:10] = 0
    rec[10:20] = 1
    df["recurrence_event"] = rec
    csv_bytes = df.to_csv(index=False).encode("utf-8")

    tr_ds = api_client.post(
        "/api/models/survival/train",
        params={"cohort_name": "int_surv", "epochs": 10},
        files={"file": ("surv.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert tr_ds.status_code == 200
    assert tr_ds.json()["status"] == "TRAINED"

    tr_xgb = api_client.post(
        "/api/models/recurrence/train",
        params={"cohort_name": "int_rec"},
        files={"file": ("rec.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert tr_xgb.status_code == 200
    assert tr_xgb.json()["status"] == "TRAINED"

    # Trained predictions + SHAP
    ds_tr = api_client.post("/api/patients/INT-ML-A/predictions/survival")
    assert ds_tr.status_code == 200
    assert ds_tr.json()["prediction"]["status"] == "PREDICTED"
    assert ds_tr.json()["shap"]["status"] == "AVAILABLE"

    xgb_tr = api_client.post("/api/patients/INT-ML-A/predictions/recurrence")
    assert xgb_tr.status_code == 200
    assert xgb_tr.json()["prediction"]["status"] == "PREDICTED"
    assert xgb_tr.json()["shap"]["status"] == "AVAILABLE"

    exps = api_client.get("/api/patients/INT-ML-A/explanations")
    assert exps.status_code == 200
    assert exps.json()["live_status"]["xgboost_recurrence"]["status"] == "AVAILABLE"
    assert exps.json()["live_status"]["deepsurv_survival"]["status"] == "AVAILABLE"
    assert len(exps.json()["stored_explanations"]) >= 2


def test_rag_chat_routing_and_dashboard_endpoints(api_client, monkeypatch):
    assert _create_patient(api_client, "INT-RAG-A", "Breast", "ER-98-UNIQUE").status_code == 201
    assert _create_patient(api_client, "INT-RAG-B", "Lung", "KRAS-SECRET-G12C").status_code == 201

    monkeypatch.setattr("app.rag.chatbot.load_kb_vectorstore", lambda: object())
    monkeypatch.setattr(
        "app.rag.chatbot.search_general_knowledge",
        lambda query, k=4, cancer_filter=None: [
            {
                "source_type": "GENERAL_CANCER_KB",
                "source": "Cancer_KB.pdf",
                "page": 101,
                "cancer_topic": cancer_filter or "General Oncology",
                "score": 0.15,
                "content": "Early screening reduces oncology mortality.",
            }
        ],
    )

    r_gen = api_client.post(
        "/api/chat",
        json={"query": "What is screening for breast cancer?", "patient_id": None, "session_id": "s1"},
    )
    assert r_gen.status_code == 200
    assert r_gen.json()["query_route"] == "general_cancer"
    assert r_gen.json()["evidence_summary"]["general_kb_passages"] == 1

    r_pat = api_client.post(
        "/api/chat",
        json={"query": "Summarize this patient's biomarkers", "patient_id": "INT-RAG-A", "session_id": "s1"},
    )
    assert r_pat.status_code == 200
    assert r_pat.json()["query_route"] == "patient_specific"
    assert "ER-98-UNIQUE" in r_pat.json()["generated_answer"]
    assert "KRAS-SECRET-G12C" not in r_pat.json()["generated_answer"]

    r_hyb = api_client.post(
        "/api/chat",
        json={
            "query": "Explain breast cancer guidelines and this patient's stage",
            "patient_id": "INT-RAG-A",
            "session_id": "s1",
        },
    )
    assert r_hyb.status_code == 200
    assert r_hyb.json()["query_route"] == "hybrid"

    hist = api_client.get("/api/chat/history", params={"patient_id": "INT-RAG-A"})
    assert hist.status_code == 200
    assert len(hist.json()) == 2

    dash = api_client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    assert dash.json()["metrics"]["total_patients"] == 2
