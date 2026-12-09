"""Patient management CRUD and strict patient-scoped queries."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.models.entities import (
    AnomalyAlert,
    Biomarker,
    MedicalReport,
    Patient,
    WearableReading,
)
from app.schemas.schemas import PatientCreate, PatientSummaryOut, PatientUpdate


def list_patients(
    db: Session,
    search: Optional[str] = None,
    cancer_type: Optional[str] = None,
    patient_id: Optional[str] = None,
) -> List[PatientSummaryOut]:
    """List patients with optional patient_id search and cancer_type filter."""
    query = db.query(Patient)
    if patient_id:
        query = query.filter(Patient.patient_id == patient_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Patient.patient_id.ilike(term))
    if cancer_type and cancer_type.lower() != "all":
        query = query.filter(func.lower(Patient.cancer_type) == cancer_type.strip().lower())

    patients = query.order_by(Patient.patient_id.asc()).all()
    results: List[PatientSummaryOut] = []
    for p in patients:
        report_count = db.query(MedicalReport).filter(MedicalReport.patient_id == p.patient_id).count()
        wearable_count = db.query(WearableReading).filter(WearableReading.patient_id == p.patient_id).count()
        alert_count = db.query(AnomalyAlert).filter(AnomalyAlert.patient_id == p.patient_id).count()
        results.append(
            PatientSummaryOut(
                patient_id=p.patient_id,
                age=p.age,
                sex=p.sex,
                cancer_type=p.cancer_type,
                diagnosis_date=p.diagnosis_date,
                stage=p.stage,
                site=p.site,
                histology=p.histology,
                is_synthetic=p.is_synthetic,
                report_count=report_count,
                wearable_count=wearable_count,
                alert_count=alert_count,
            )
        )
    return results


def get_patient_or_404(db: Session, patient_id: str) -> Patient:
    """Fetch a single patient strictly by validated patient_id."""
    pid = validate_patient_id(patient_id)
    patient = db.get(Patient, pid)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{pid}' not found.",
        )
    return patient


def create_patient(db: Session, payload: PatientCreate) -> Patient:
    """Create a new patient record with optional initial biomarkers."""
    pid = validate_patient_id(payload.patient_id)
    if db.get(Patient, pid) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Patient '{pid}' already exists.",
        )
    patient = Patient(
        patient_id=pid,
        age=payload.age,
        sex=payload.sex,
        cancer_type=payload.cancer_type,
        diagnosis_date=payload.diagnosis_date,
        stage=payload.stage,
        site=payload.site,
        histology=payload.histology,
        demographics=payload.demographics,
        symptoms=payload.symptoms,
        medical_history=payload.medical_history,
        is_synthetic=payload.is_synthetic,
    )
    db.add(patient)
    db.flush()

    for b_name, b_val in payload.biomarkers.items():
        db.add(
            Biomarker(
                patient_id=pid,
                name=b_name,
                value=b_val,
                date=payload.diagnosis_date,
                is_synthetic=payload.is_synthetic,
            )
        )

    db.commit()
    db.refresh(patient)
    return patient


def update_patient(db: Session, patient_id: str, payload: PatientUpdate) -> Patient:
    """Update explicit patient fields without touching unrelated patients."""
    patient = get_patient_or_404(db, patient_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(patient, field, value)
    db.commit()
    db.refresh(patient)
    return patient


def delete_patient(db: Session, patient_id: str) -> None:
    """Delete a patient and cascade-delete all linked records."""
    patient = get_patient_or_404(db, patient_id)
    db.delete(patient)
    db.commit()
