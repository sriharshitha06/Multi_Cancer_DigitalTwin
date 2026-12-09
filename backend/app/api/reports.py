"""Medical report upload, preview, EasyOCR+BioBERT processing, and approval endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.models.entities import ExtractedReportData, MedicalReport
from app.schemas.schemas import (
    ExtractedReportDataOut,
    MedicalReportOut,
    ReportApprovalRequest,
)
from app.services import report_service

router = APIRouter(tags=["Medical Reports"])


@router.post(
    "/api/patients/{patient_id}/reports",
    response_model=MedicalReportOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_report_endpoint(
    patient_id: str,
    report_type: str = Form(default="pathology"),
    report_date: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return await report_service.upload_patient_report(
        db=db,
        patient_id=patient_id,
        report_type=report_type,
        file=file,
        report_date=report_date,
    )


@router.get("/api/patients/{patient_id}/reports", response_model=List[MedicalReportOut])
def list_patient_reports_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return report_service.list_patient_reports(db, patient_id)


@router.get("/api/reports", response_model=List[MedicalReportOut])
def list_all_reports_endpoint(
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)
):
    query = db.query(MedicalReport)
    if not principal.is_admin:
        query = query.filter(MedicalReport.patient_id == principal.patient_id)
    return query.order_by(MedicalReport.upload_date.desc()).all()


@router.get("/api/reports/{report_id}")
def get_report_detail_endpoint(report_id: int, db: Session = Depends(get_db)):
    report = report_service.get_report_or_404(db, report_id)
    latest_extraction = (
        db.query(ExtractedReportData)
        .filter(ExtractedReportData.report_id == report_id)
        .order_by(ExtractedReportData.created_at.desc())
        .first()
    )
    return {
        "report": MedicalReportOut.model_validate(report),
        "latest_extraction": (
            ExtractedReportDataOut.model_validate(latest_extraction) if latest_extraction else None
        ),
        "preview_url": f"/api/reports/{report.report_id}/file",
    }


@router.get("/api/reports/{report_id}/file")
def preview_report_file_endpoint(report_id: int, db: Session = Depends(get_db)):
    report = report_service.get_report_or_404(db, report_id)
    path = report_service.resolve_report_file_path(report)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file not found on disk.")
    ext = path.suffix.lower()
    media_type = "application/pdf" if ext == ".pdf" else f"image/{ext.lstrip('.')}"
    return FileResponse(path=str(path), media_type=media_type, filename=report.file_name)


@router.post("/api/reports/{report_id}/process")
def process_report_endpoint(report_id: int, db: Session = Depends(get_db)):
    result = report_service.process_medical_report(db, report_id)
    ext = result.get("extraction")
    return {
        "report_id": result["report_id"],
        "patient_id": result["patient_id"],
        "processing_status": result["processing_status"],
        "error": result.get("error"),
        "extraction": ExtractedReportDataOut.model_validate(ext) if ext else None,
    }


@router.post("/api/reports/{report_id}/approve", response_model=ExtractedReportDataOut)
def approve_report_endpoint(
    report_id: int, payload: ReportApprovalRequest, db: Session = Depends(get_db)
):
    return report_service.approve_report_extraction(db, report_id, payload)
