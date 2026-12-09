"""Cancer category management organizing stored patient records without fake classifiers."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.models.entities import Patient

router = APIRouter(prefix="/api/cancer-management", tags=["Cancer Management"])

SUPPORTED_CATEGORIES = ["Breast", "Lung", "Oral", "Cervical", "Colon"]


@router.get("")
def get_cancer_management_overview(
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)
):
    """Group patients by their stored cancer_type field."""
    query = db.query(Patient)
    if not principal.is_admin:
        query = query.filter(Patient.patient_id == principal.patient_id)
    patients = query.order_by(Patient.patient_id.asc()).all()
    grouped: Dict[str, List[Dict[str, Any]]] = {cat: [] for cat in SUPPORTED_CATEGORIES}
    other: List[Dict[str, Any]] = []

    for p in patients:
        item = {
            "patient_id": p.patient_id,
            "age": p.age,
            "sex": p.sex,
            "cancer_type": p.cancer_type,
            "stage": p.stage,
            "site": p.site,
            "histology": p.histology,
            "diagnosis_date": p.diagnosis_date,
            "is_synthetic": p.is_synthetic,
        }
        matched = next((c for c in SUPPORTED_CATEGORIES if c.lower() == p.cancer_type.lower()), None)
        if matched:
            grouped[matched].append(item)
        else:
            other.append(item)

    return {
        "supported_categories": SUPPORTED_CATEGORIES,
        "categorization_method": "Stored clinical record field (`patient.cancer_type`); no artificial cancer classifier is fabricated.",
        "categories": [
            {"category": cat, "count": len(grouped[cat]), "patients": grouped[cat]}
            for cat in SUPPORTED_CATEGORIES
        ],
        "other": other,
    }
