"""Clinical feature preparation shared across DeepSurv, XGBoost, and SHAP."""

import re
from typing import Any, Dict, List, Tuple

import numpy as np
from sqlalchemy.orm import Session

from app.models.entities import Biomarker, ClinicalObservation, Patient, TreatmentHistory

FEATURE_NAMES: List[str] = [
    "age",
    "sex_female",
    "cancer_breast",
    "cancer_lung",
    "cancer_oral",
    "cancer_cervical",
    "cancer_colon",
    "stage_ordinal",
    "hemoglobin_g_dl",
    "wbc_10e9_l",
    "platelets_10e9_l",
    "cea_ng_ml",
    "positive_biomarker_count",
    "symptom_count",
    "treatment_count",
]


def parse_stage_ordinal(stage_text: str | None) -> float:
    """Map clinical stage text (I, II, III, IV) into an ordinal numeric scale."""
    if not stage_text:
        return 0.0
    upper = stage_text.upper()
    if re.search(r"\bIV\b|STAGE\s*4", upper):
        return 4.0
    if re.search(r"\bIII[A-C]?\b|STAGE\s*3", upper):
        return 3.0
    if re.search(r"\bII[A-C]?\b|STAGE\s*2", upper):
        return 2.0
    if re.search(r"\bI[A-B]?[0-9]?\b|STAGE\s*1", upper):
        return 1.0
    return 0.0


def extract_patient_feature_dict(db: Session, patient: Patient) -> Dict[str, float]:
    """Build deterministic numeric feature map strictly from one patient's records."""
    pid = patient.patient_id
    cancer = (patient.cancer_type or "").strip().lower()
    sex_female = 1.0 if (patient.sex or "").strip().lower() == "female" else 0.0

    observations = db.query(ClinicalObservation).filter(ClinicalObservation.patient_id == pid).all()
    biomarkers = db.query(Biomarker).filter(Biomarker.patient_id == pid).all()
    treatments = db.query(TreatmentHistory).filter(TreatmentHistory.patient_id == pid).count()

    lab_values = {"hemoglobin": 12.0, "wbc": 7.0, "platelets": 250.0, "cea": 2.0}
    for obs in observations:
        obs_name = obs.observation_type.lower()
        try:
            num_val = float(obs.value)
        except (TypeError, ValueError):
            continue
        if "hemoglobin" in obs_name:
            lab_values["hemoglobin"] = num_val
        elif "wbc" in obs_name:
            lab_values["wbc"] = num_val
        elif "platelet" in obs_name:
            lab_values["platelets"] = num_val
        elif "cea" in obs_name:
            lab_values["cea"] = num_val

    pos_biomarkers = sum(
        1
        for b in biomarkers
        if any(tok in b.value.lower() for tok in ("positive", "detected", "high-risk"))
        and "not detected" not in b.value.lower()
    )

    return {
        "age": float(patient.age),
        "sex_female": sex_female,
        "cancer_breast": 1.0 if cancer == "breast" else 0.0,
        "cancer_lung": 1.0 if cancer == "lung" else 0.0,
        "cancer_oral": 1.0 if cancer == "oral" else 0.0,
        "cancer_cervical": 1.0 if cancer == "cervical" else 0.0,
        "cancer_colon": 1.0 if cancer == "colon" else 0.0,
        "stage_ordinal": parse_stage_ordinal(patient.stage),
        "hemoglobin_g_dl": lab_values["hemoglobin"],
        "wbc_10e9_l": lab_values["wbc"],
        "platelets_10e9_l": lab_values["platelets"],
        "cea_ng_ml": lab_values["cea"],
        "positive_biomarker_count": float(pos_biomarkers),
        "symptom_count": float(len(patient.symptoms or [])),
        "treatment_count": float(treatments),
    }


def feature_dict_to_vector(feature_dict: Dict[str, float]) -> Tuple[np.ndarray, List[str]]:
    """Convert feature dictionary into an ordered float32 numpy vector."""
    vec = np.array([float(feature_dict.get(name, 0.0)) for name in FEATURE_NAMES], dtype=np.float32)
    return vec, list(FEATURE_NAMES)
