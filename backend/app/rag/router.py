"""Query classifier routing questions to General KB, Patient Digital Twin, or Hybrid."""

import re
from typing import Optional

PATIENT_CUES = (
    "this patient",
    "selected patient",
    "the patient",
    "patient's",
    "their ",
    "her ",
    "his ",
    "biomarker",
    "lab ",
    "labs",
    "hemoglobin",
    "wbc",
    "platelets",
    "cea",
    "report",
    "ocr",
    "wearable",
    "heart rate",
    "spo2",
    "steps",
    "anomaly",
    "alert",
    "prediction",
    "survival",
    "recurrence",
    "shap",
    "follow-up",
    "followup",
    "treatment history",
    "stage",
    "histology",
)

GENERAL_CUES = (
    "what is",
    "explain",
    "general",
    "guideline",
    "risk factor",
    "screening",
    "symptom",
    "symptoms of",
    "overview",
    "diagnosis method",
    "staging",
    "how does",
    "why does",
    "concept",
    "breast cancer",
    "lung cancer",
    "oral cancer",
    "cervical cancer",
    "colon cancer",
    "colorectal cancer",
)


def classify_query_route(query: str, patient_id: Optional[str]) -> str:
    """Route query to 'general_cancer', 'patient_specific', or 'hybrid'."""
    lower = query.lower()
    mentions_patient_id = bool(patient_id and patient_id.lower() in lower) or bool(
        re.search(r"\bsyn-[a-z]{2}-\d{3}\b", lower)
    )
    has_patient_cue = mentions_patient_id or any(cue in lower for cue in PATIENT_CUES)
    has_general_cue = any(cue in lower for cue in GENERAL_CUES)

    if not patient_id:
        return "general_cancer"
    if has_patient_cue and has_general_cue:
        return "hybrid"
    if has_patient_cue:
        return "patient_specific"
    if has_general_cue:
        return "general_cancer"
    return "hybrid"
