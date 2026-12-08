"""Medical report upload, preview resolution, OCR+BioBERT processing, and human approval."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Dict, List, Optional
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import resolve_safe_path, validate_patient_id, validate_report_upload
from app.models.entities import (
    Biomarker,
    ClinicalObservation,
    ExtractedReportData,
    MedicalReport,
)
from app.ocr.biobert_extractor import process_with_biobert
from app.ocr.easyocr_engine import run_easyocr
from app.schemas.schemas import ReportApprovalRequest
from app.services.patient_service import get_patient_or_404

logger = logging.getLogger(__name__)


def resolve_report_file_path(report: MedicalReport) -> Path:
    """Safely resolve a report file inside Data/patient_dataset/reports or backend/uploads."""
    settings = get_settings()
    if report.source_origin == "dataset":
        candidate = resolve_safe_path(settings.project_root, report.file_path)
        resolve_safe_path(settings.dataset_path / "reports", str(candidate))
        return candidate
    return resolve_safe_path(settings.upload_path, str((settings.project_root / report.file_path).resolve()))


async def upload_patient_report(
    db: Session,
    patient_id: str,
    report_type: str,
    file: UploadFile,
    report_date: Optional[str] = None,
) -> MedicalReport:
    """Validate and save an uploaded medical report scoped to patient_id."""
    settings = get_settings()
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)

    content = await file.read()
    safe_name = validate_report_upload(
        file.filename or "report.pdf",
        len(content),
        settings.MAX_UPLOAD_SIZE_MB,
    )

    patient_dir = (settings.upload_path / pid).resolve()
    resolve_safe_path(settings.upload_path, str(patient_dir))
    patient_dir.mkdir(parents=True, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
    dest_path = resolve_safe_path(patient_dir, unique_name)
    dest_path.write_bytes(content)

    rel_path = (
        dest_path.relative_to(settings.project_root).as_posix()
        if dest_path.is_relative_to(settings.project_root)
        else dest_path.as_posix()
    )
    report = MedicalReport(
        patient_id=pid,
        report_type=report_type.strip().lower() or "other",
        document_id=f"{pid}-UPLOAD-{uuid.uuid4().hex[:6].upper()}",
        file_name=safe_name,
        file_path=rel_path,
        source_origin="uploaded",
        report_date=report_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        processing_status="pending",
        is_synthetic=patient.is_synthetic,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    logger.info("Uploaded report %s for patient %s -> %s", report.report_id, pid, rel_path)
    return report


def list_patient_reports(db: Session, patient_id: str) -> List[MedicalReport]:
    """Return all reports strictly belonging to patient_id."""
    pid = validate_patient_id(patient_id)
    get_patient_or_404(db, pid)
    return (
        db.query(MedicalReport)
        .filter(MedicalReport.patient_id == pid)
        .order_by(MedicalReport.upload_date.desc())
        .all()
    )


def get_report_or_404(db: Session, report_id: int) -> MedicalReport:
    """Return a single report by report_id or raise 404."""
    report = db.get(MedicalReport, report_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medical report {report_id} not found.",
        )
    return report


def process_medical_report(db: Session, report_id: int) -> Dict[str, object]:
    """Execute EasyOCR -> BioBERT -> structured extraction pipeline for a report."""
    report = get_report_or_404(db, report_id)
    file_path = resolve_report_file_path(report)
    if not file_path.exists():
        report.processing_status = "error"
        report.processing_error = f"Source file missing on disk: {report.file_path}"
        db.commit()
        raise HTTPException(status_code=404, detail=report.processing_error)

    ocr_result = run_easyocr(file_path)
    if ocr_result["status"] != "success":
        report.processing_status = ocr_result["status"]
        report.processing_error = ocr_result.get("error")
        db.commit()
        return {
            "report_id": report.report_id,
            "patient_id": report.patient_id,
            "processing_status": report.processing_status,
            "error": report.processing_error,
            "ocr_result": ocr_result,
            "extraction": None,
        }

    biobert_result = process_with_biobert(ocr_result["extracted_text"])

    # Determine honest pipeline status
    if not biobert_result.get("biobert_loaded"):
        pipeline_status = "partial_biobert_unavailable"
        report.processing_status = "biobert_unavailable"
        report.processing_error = biobert_result.get("error")
    else:
        pipeline_status = "processed_pending_approval"
        report.processing_status = "processed"
        report.processing_error = None

    # Verify patient ID match if detected inside OCR text
    detected_pid = (biobert_result.get("structured_data") or {}).get("detected_patient_id")
    patient_id_match = (
        detected_pid is None or detected_pid.strip().upper() == report.patient_id.strip().upper()
    )

    model_status = {
        "ocr_status": ocr_result["status"],
        "ocr_confidence": ocr_result["mean_confidence"],
        "pages_processed": ocr_result["pages_processed"],
        "biobert_status": biobert_result["status"],
        "biobert_loaded": biobert_result["biobert_loaded"],
        "biobert_meta": biobert_result.get("biobert_meta"),
        "biobert_error": biobert_result.get("error"),
        "patient_id_verified": patient_id_match,
        "detected_patient_id": detected_pid,
        "pipeline_status": pipeline_status,
    }

    extraction = ExtractedReportData(
        report_id=report.report_id,
        patient_id=report.patient_id,
        ocr_engine=ocr_result["ocr_engine"],
        extracted_text=ocr_result["extracted_text"],
        biobert_entities=biobert_result.get("entities", []),
        structured_data=biobert_result.get("structured_data", {}),
        model_status=model_status,
        approval_status="pending_review",
    )
    db.add(extraction)
    db.commit()
    db.refresh(extraction)
    db.refresh(report)

    return {
        "report_id": report.report_id,
        "patient_id": report.patient_id,
        "processing_status": report.processing_status,
        "error": report.processing_error,
        "extraction": extraction,
    }


def approve_report_extraction(
    db: Session, report_id: int, payload: ReportApprovalRequest
) -> ExtractedReportData:
    """Save human-reviewed structured data and update the patient's Digital Twin on approval."""
    report = get_report_or_404(db, report_id)
    patient = get_patient_or_404(db, report.patient_id)

    extraction = (
        db.query(ExtractedReportData)
        .filter(ExtractedReportData.report_id == report_id)
        .order_by(ExtractedReportData.created_at.desc())
        .first()
    )
    if extraction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No extracted data exists yet for report {report_id}. Run processing first.",
        )

    extraction.structured_data = payload.structured_data
    extraction.approval_status = payload.approval_status
    extraction.reviewed_by = payload.reviewed_by
    extraction.reviewed_at = datetime.now(timezone.utc)

    if payload.approval_status == "approved" and payload.apply_to_digital_twin:
        data = payload.structured_data
        # Only fill missing patient core fields without silently overwriting existing ones
        if data.get("stage") and not patient.stage:
            patient.stage = str(data["stage"])
        if data.get("tumour_site") and not patient.site:
            patient.site = str(data["tumour_site"])
        if data.get("histology") and not patient.histology:
            patient.histology = str(data["histology"])

        # Add newly approved biomarkers linked to source_report_id
        existing_biomarkers = {
            (b.name.lower(), b.value.lower())
            for b in db.query(Biomarker).filter(Biomarker.patient_id == patient.patient_id).all()
        }
        for b_name, b_val in (data.get("biomarkers") or {}).items():
            key = (str(b_name).strip().lower(), str(b_val).strip().lower())
            if key not in existing_biomarkers:
                db.add(
                    Biomarker(
                        patient_id=patient.patient_id,
                        name=str(b_name).strip(),
                        value=str(b_val).strip(),
                        date=data.get("report_date") or report.report_date,
                        source_report_id=report.report_id,
                        is_synthetic=patient.is_synthetic,
                    )
                )
                existing_biomarkers.add(key)

        # Add newly approved lab observations linked to source_report_id
        existing_obs = {
            (o.observation_type.lower(), str(o.value).lower(), o.observation_date or "")
            for o in db.query(ClinicalObservation)
            .filter(ClinicalObservation.patient_id == patient.patient_id)
            .all()
        }
        for lab in data.get("labs") or []:
            obs_type = f"Lab: {lab.get('test', 'Test')}"
            obs_val = str(lab.get("value", ""))
            obs_date = lab.get("date") or data.get("report_date") or report.report_date or ""
            key = (obs_type.lower(), obs_val.lower(), obs_date)
            if obs_val and key not in existing_obs:
                db.add(
                    ClinicalObservation(
                        patient_id=patient.patient_id,
                        observation_type=obs_type,
                        value=obs_val,
                        unit=lab.get("unit"),
                        observation_date=obs_date or None,
                        source_report_id=report.report_id,
                        is_synthetic=patient.is_synthetic,
                    )
                )
                existing_obs.add(key)

        report.processing_status = "approved"

    db.commit()
    db.refresh(extraction)
    return extraction
