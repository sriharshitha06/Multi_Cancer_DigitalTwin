"""Unit tests for dual-source RAG routing, patient isolation, and OCR+BioBERT report workflow."""

from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
import pytest

from app.digital_twin.aggregator import build_patient_digital_twin
from app.ocr.biobert_extractor import _extract_structured_clinical_fields, process_with_biobert
from app.rag.chatbot import run_rag_chat
from app.rag.patient_retriever import retrieve_patient_context
from app.rag.router import classify_query_route
from app.schemas.schemas import PatientCreate, ReportApprovalRequest
from app.services import patient_service, report_service


def test_dual_source_rag_query_routing():
    assert classify_query_route("What are screening methods for cervical cancer?", None) == "general_cancer"
    assert classify_query_route("What are screening methods for cervical cancer?", "SYN-CE-001") == "general_cancer"
    assert classify_query_route("Summarize this patient's biomarkers and wearable alerts", "SYN-BR-001") == "patient_specific"
    assert classify_query_route("What are screening guidelines for breast cancer and this patient's stage?", "SYN-BR-001") == "hybrid"
    assert classify_query_route("Anything interesting here?", "SYN-BR-001") == "hybrid"


def test_patient_retriever_and_rag_chat_isolation(db_session, monkeypatch):
    patient_service.create_patient(
        db_session,
        PatientCreate(
            patient_id="RAG-PAT-001",
            age=48,
            sex="Female",
            cancer_type="Breast",
            diagnosis_date="2025-01-12",
            stage="Stage IIA",
            symptoms=["Palpable breast lump"],
            biomarkers={"ER": "Positive (90%)"},
            is_synthetic=True,
        ),
    )
    patient_service.create_patient(
        db_session,
        PatientCreate(
            patient_id="RAG-PAT-002",
            age=63,
            sex="Male",
            cancer_type="Lung",
            diagnosis_date="2025-01-15",
            stage="Stage IIIA",
            symptoms=["Persistent cough"],
            biomarkers={"EGFR": "L858R-SECRET-TOKEN"},
            is_synthetic=True,
        ),
    )

    docs_p1 = retrieve_patient_context(db_session, "RAG-PAT-001", "Summarize biomarkers", k=4)
    assert len(docs_p1) > 0
    assert all(d["patient_id"] == "RAG-PAT-001" for d in docs_p1)
    assert all("L858R-SECRET-TOKEN" not in d["content"] for d in docs_p1)

    # Stub general KB vectorstore lookup so unit test stays fast and offline-safe
    monkeypatch.setattr("app.rag.chatbot.load_kb_vectorstore", lambda: object())
    monkeypatch.setattr(
        "app.rag.chatbot.search_general_knowledge",
        lambda query, k=4, cancer_filter=None: [
            {
                "source_type": "GENERAL_CANCER_KB",
                "source": "Cancer_KB.pdf",
                "page": 42,
                "cancer_topic": cancer_filter or "Breast",
                "score": 0.12,
                "content": "Mammography and clinical breast examination support early breast cancer detection.",
            }
        ],
    )

    res_patient = run_rag_chat(
        db_session,
        query="Summarize this patient's biomarkers and stage",
        patient_id="RAG-PAT-001",
        session_id="unit-sess-1",
    )
    assert res_patient["query_route"] == "patient_specific"
    assert res_patient["evidence_summary"]["isolated_to_patient_id"] == "RAG-PAT-001"
    assert "ER=Positive (90%)" in res_patient["generated_answer"]
    assert "L858R-SECRET-TOKEN" not in res_patient["generated_answer"]

    res_hybrid = run_rag_chat(
        db_session,
        query="Explain breast cancer screening guidelines and this patient's stage",
        patient_id="RAG-PAT-001",
        session_id="unit-sess-1",
    )
    assert res_hybrid["query_route"] == "hybrid"
    assert res_hybrid["evidence_summary"]["general_kb_passages"] == 1
    assert res_hybrid["evidence_summary"]["patient_records_used"] >= 1


def test_biobert_structured_extraction_and_report_workflow(db_session, isolated_env, monkeypatch):
    sample_ocr_text = (
        "Patient ID: REP-PAT-001\n"
        "Document ID: DOC-999\n"
        "Document date: 2025-02-14\n"
        "Cancer category: Breast\n"
        "Tumour site: Left breast\n"
        "Histology: Invasive ductal carcinoma\n"
        "Clinical stage: Stage IIA\n"
        "ER: Positive (95%)\n"
        "PR: Positive (80%)\n"
        "HER2: Negative\n"
        "Hemoglobin: 12.6 g/dL (2025-02-14)\n"
    )
    structured = _extract_structured_clinical_fields(sample_ocr_text)
    assert structured["detected_patient_id"] == "REP-PAT-001"
    assert structured["biomarkers"]["ER"] == "Positive (95%)"
    assert structured["labs"][0]["test"] == "Hemoglobin"
    assert structured["labs"][0]["value"] == "12.6"

    patient_service.create_patient(
        db_session,
        PatientCreate(
            patient_id="REP-PAT-001",
            age=51,
            sex="Female",
            cancer_type="Breast",
            diagnosis_date="2025-02-01",
            is_synthetic=True,
        ),
    )

    # Upload a minimal valid PDF file via UploadFile
    import asyncio
    upload = UploadFile(filename="biopsy_test.pdf", file=BytesIO(b"%PDF-1.4\n%fake-pdf-bytes\n"))
    report = asyncio.run(
        report_service.upload_patient_report(
            db=db_session,
            patient_id="REP-PAT-001",
            report_type="biopsy",
            file=upload,
            report_date="2025-02-14",
        )
    )
    assert report.processing_status == "pending"
    assert Path(report.file_path).name.endswith("biopsy_test.pdf")

    # Mock EasyOCR + BioBERT forward pass for fast unit verification
    monkeypatch.setattr(
        "app.services.report_service.run_easyocr",
        lambda _path: {
            "status": "success",
            "ocr_engine": "EasyOCR",
            "extracted_text": sample_ocr_text,
            "pages_processed": 1,
            "mean_confidence": 0.91,
            "error": None,
        },
    )
    monkeypatch.setattr(
        "app.services.report_service.process_with_biobert",
        lambda text: {
            "status": "success",
            "biobert_model": "dmis-lab/biobert-base-cased-v1.2",
            "biobert_loaded": True,
            "biobert_meta": {"token_count": 64, "embedding_dim": 768},
            "error": None,
            "entities": [{"label": "BIOMARKER", "text": "ER: Positive (95%)"}],
            "structured_data": _extract_structured_clinical_fields(text),
        },
    )

    proc = report_service.process_medical_report(db_session, report.report_id)
    assert proc["processing_status"] == "processed"
    assert proc["extraction"].model_status["patient_id_verified"] is True

    # Approve extraction and verify Digital Twin is updated
    approved = report_service.approve_report_extraction(
        db_session,
        report.report_id,
        ReportApprovalRequest(
            structured_data=proc["extraction"].structured_data,
            approval_status="approved",
            reviewed_by="dr-reviewer",
            apply_to_digital_twin=True,
        ),
    )
    assert approved.approval_status == "approved"
    twin = build_patient_digital_twin(db_session, "REP-PAT-001")
    assert twin.overview["stage"] == "Stage IIA"
    assert twin.overview["site"] == "Left breast"
    assert any(b["name"] == "ER" for b in twin.clinical_profile["biomarkers"])
    assert any(o["observation_type"] == "Lab: Hemoglobin" for o in twin.clinical_profile["observations_and_labs"])

    # Empty text guard in process_with_biobert
    empty_bio = process_with_biobert("   ")
    assert empty_bio["status"] == "error"
