"""Individual patient Digital Twin REST endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.digital_twin.aggregator import build_patient_digital_twin, update_patient_digital_twin
from app.schemas.schemas import DigitalTwinOut, DigitalTwinUpdateRequest

router = APIRouter(prefix="/api/patients/{patient_id}/digital-twin", tags=["Digital Twin"])


@router.get("", response_model=DigitalTwinOut)
def get_digital_twin_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return build_patient_digital_twin(db, patient_id)


@router.post("/update", response_model=DigitalTwinOut)
def update_digital_twin_endpoint(
    patient_id: str, payload: DigitalTwinUpdateRequest, db: Session = Depends(get_db)
):
    return update_patient_digital_twin(db, patient_id, payload)
