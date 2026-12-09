"""Patient CRUD endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.schemas.schemas import (
    PatientCreate,
    PatientDetailOut,
    PatientSummaryOut,
    PatientUpdate,
)
from app.services import patient_service

router = APIRouter(prefix="/api/patients", tags=["Patients"])


@router.get("", response_model=List[PatientSummaryOut])
def list_patients_endpoint(
    search: Optional[str] = Query(default=None, description="Filter by patient_id substring"),
    cancer_type: Optional[str] = Query(default=None, description="Filter by cancer category"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    return patient_service.list_patients(
        db,
        search=search,
        cancer_type=cancer_type,
        patient_id=None if principal.is_admin else principal.patient_id,
    )


@router.post("", response_model=PatientDetailOut, status_code=status.HTTP_201_CREATED)
def create_patient_endpoint(payload: PatientCreate, db: Session = Depends(get_db)):
    return patient_service.create_patient(db, payload)


@router.get("/{patient_id}", response_model=PatientDetailOut)
def get_patient_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return patient_service.get_patient_or_404(db, patient_id)


@router.put("/{patient_id}", response_model=PatientDetailOut)
def update_patient_endpoint(patient_id: str, payload: PatientUpdate, db: Session = Depends(get_db)):
    return patient_service.update_patient(db, patient_id, payload)


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient_endpoint(patient_id: str, db: Session = Depends(get_db)):
    patient_service.delete_patient(db, patient_id)
    return None
