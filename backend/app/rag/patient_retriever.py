"""Strictly isolated per-patient LangChain retriever (Source B)."""

from typing import Any, Dict, List

from langchain_core.documents import Document
from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.digital_twin.aggregator import build_patient_digital_twin


def build_patient_documents(db: Session, patient_id: str) -> List[Document]:
    """Convert one patient's Digital Twin records into isolated LangChain Documents."""
    pid = validate_patient_id(patient_id)
    twin = build_patient_digital_twin(db, pid)
    ov = twin.overview
    cp = twin.clinical_profile
    tf = twin.treatment_and_followup
    mon = twin.monitoring

    docs: List[Document] = []

    docs.append(
        Document(
            page_content=(
                f"Patient {pid} Overview: Age {ov['age']}, Sex {ov['sex']}, Cancer Type {ov['cancer_type']}, "
                f"Diagnosis Date {ov['diagnosis_date']}, Stage {ov.get('stage') or 'Not recorded'}, "
                f"Tumour Site {ov.get('site') or 'Not recorded'}, Histology {ov.get('histology') or 'Not recorded'}. "
                f"Synthetic record: {ov.get('is_synthetic')}."
            ),
            metadata={"patient_id": pid, "section": "overview", "source_type": "PATIENT_DIGITAL_TWIN"},
        )
    )

    biomarker_text = ", ".join(f"{b['name']}={b['value']}" for b in cp["biomarkers"]) or "None recorded"
    labs_text = ", ".join(
        f"{o['observation_type']}: {o['value']} {o.get('unit') or ''} ({o.get('observation_date') or 'undated'})"
        for o in cp["observations_and_labs"]
    ) or "None recorded"
    docs.append(
        Document(
            page_content=(
                f"Patient {pid} Clinical Profile: Symptoms: {'; '.join(cp['symptoms']) or 'None'}. "
                f"Medical History: {'; '.join(cp['medical_history']) or 'None'}. "
                f"Biomarkers: {biomarker_text}. "
                f"Labs & Observations: {labs_text}."
            ),
            metadata={"patient_id": pid, "section": "clinical_profile", "source_type": "PATIENT_DIGITAL_TWIN"},
        )
    )

    for rep in twin.medical_reports:
        ext = rep.get("extraction")
        ext_summary = ""
        if ext:
            ext_summary = (
                f" | Approval: {ext['approval_status']} | Structured: {ext['structured_data']} "
                f"| OCR excerpt: {ext['extracted_text'][:400]}"
            )
        docs.append(
            Document(
                page_content=(
                    f"Patient {pid} Medical Report ({rep['report_type']}): File {rep['file_name']}, "
                    f"Date {rep.get('report_date')}, Status {rep['processing_status']}{ext_summary}"
                ),
                metadata={
                    "patient_id": pid,
                    "section": f"report:{rep['file_name']}",
                    "source_type": "PATIENT_REPORT",
                },
            )
        )

    tr_text = "; ".join(f"{t['event_date']}: {t['description']}" for t in tf["treatments"]) or "None"
    fu_text = "; ".join(f"{f['followup_date']}: {f['description']}" for f in tf["followups"]) or "None"
    docs.append(
        Document(
            page_content=(
                f"Patient {pid} Treatments & Follow-up: Treatments: {tr_text}. Follow-ups: {fu_text}."
            ),
            metadata={"patient_id": pid, "section": "treatment_followup", "source_type": "PATIENT_DIGITAL_TWIN"},
        )
    )

    surv = twin.predictions.get("survival", {})
    rec = twin.predictions.get("recurrence", {})
    docs.append(
        Document(
            page_content=(
                f"Patient {pid} AI Predictions & Explainability: Survival status={surv.get('status')}, "
                f"data={surv.get('prediction_data')}. Recurrence status={rec.get('status')}, "
                f"data={rec.get('prediction_data')}. Explanations={twin.explainability.get('explanations', [])}."
            ),
            metadata={"patient_id": pid, "section": "predictions", "source_type": "PATIENT_PREDICTIONS"},
        )
    )

    alert_text = "; ".join(
        f"{a['timestamp']} ({a['severity']}, score={a['anomaly_score']}): {a['reason']}"
        for a in mon["anomaly_alerts"]
    ) or "No anomalies recorded"
    docs.append(
        Document(
            page_content=(
                f"Patient {pid} Simulated Wearable Monitoring ({mon['data_source_label']}): "
                f"{mon['reading_count']} readings, Summary={mon['summary']}. "
                f"Anomaly Alerts: {alert_text}."
            ),
            metadata={"patient_id": pid, "section": "wearable_monitoring", "source_type": "PATIENT_MONITORING"},
        )
    )

    return docs


def retrieve_patient_context(db: Session, patient_id: str, query: str, k: int = 4) -> List[Dict[str, Any]]:
    """Score and retrieve only documents belonging to patient_id (zero cross-patient leakage)."""
    pid = validate_patient_id(patient_id)
    docs = build_patient_documents(db, pid)
    q_tokens = {tok for tok in query.lower().replace("?", " ").split() if len(tok) > 2}

    scored: List[Dict[str, Any]] = []
    for doc in docs:
        # Defensive invariant check: never allow mismatched patient_id metadata
        if doc.metadata.get("patient_id") != pid:
            continue
        content_lower = doc.page_content.lower()
        overlap = sum(1 for tok in q_tokens if tok in content_lower)
        # Ensure overview/clinical profile remain accessible on general patient queries
        base_boost = 1.0 if doc.metadata.get("section") in {"overview", "clinical_profile"} else 0.2
        scored.append(
            {
                "source_type": doc.metadata.get("source_type", "PATIENT_DIGITAL_TWIN"),
                "patient_id": pid,
                "section": doc.metadata.get("section"),
                "relevance_score": round(overlap + base_boost, 2),
                "content": doc.page_content,
            }
        )

    scored.sort(key=lambda item: item["relevance_score"], reverse=True)
    return scored[:k]
