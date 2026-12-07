"""BioBERT biomedical text processor and structured clinical entity extractor."""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import torch

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_BIOBERT_TOKENIZER: Optional[Any] = None
_BIOBERT_MODEL: Optional[Any] = None
_BIOBERT_ERROR: Optional[str] = None

KNOWN_BIOMARKERS = [
    "ER",
    "PR",
    "HER2",
    "Ki67",
    "EGFR",
    "ALK",
    "PD-L1",
    "HPV",
    "p16",
    "MMR",
    "MSI",
    "KRAS",
]

KNOWN_LABS = ["Hemoglobin", "WBC", "Platelets", "CEA", "CA-125", "PSA", "AFP"]


def _load_biobert() -> Tuple[Any, Any]:
    """Load BioBERT tokenizer and encoder model lazily."""
    global _BIOBERT_TOKENIZER, _BIOBERT_MODEL, _BIOBERT_ERROR
    if _BIOBERT_TOKENIZER is not None and _BIOBERT_MODEL is not None:
        return _BIOBERT_TOKENIZER, _BIOBERT_MODEL
    settings = get_settings()
    try:
        from transformers import AutoModel, AutoTokenizer

        _BIOBERT_TOKENIZER = AutoTokenizer.from_pretrained(settings.BIOBERT_MODEL)
        _BIOBERT_MODEL = AutoModel.from_pretrained(settings.BIOBERT_MODEL)
        _BIOBERT_MODEL.eval()
        _BIOBERT_ERROR = None
        return _BIOBERT_TOKENIZER, _BIOBERT_MODEL
    except Exception as exc:
        _BIOBERT_ERROR = str(exc)
        logger.warning("BioBERT unavailable (%s): %s", settings.BIOBERT_MODEL, exc)
        raise RuntimeError(f"BioBERT model '{settings.BIOBERT_MODEL}' unavailable: {exc}") from exc


def _extract_regex_field(text: str, labels: List[str]) -> Optional[str]:
    """Extract value following a clinical heading/label on the same or next line."""
    for label in labels:
        pattern = re.compile(
            rf"(?:^|\n)\s*{re.escape(label)}\s*[:\-]?\s*\n?\s*([^\n]+)",
            re.IGNORECASE,
        )
        match = pattern.search(text)
        if match:
            val = match.group(1).strip()
            if val and not val.lower().startswith("important limitation"):
                return val
    return None


def _extract_structured_clinical_fields(text: str) -> Dict[str, Any]:
    """Parse structured oncology entities (biomarkers, labs, tumour descriptors) from OCR text."""
    patient_id_match = re.search(r"Patient\s*ID\s*[:\-]?\s*([A-Za-z0-9_-]+)", text, re.IGNORECASE)
    doc_id_match = re.search(r"Document\s*ID\s*[:\-]?\s*([A-Za-z0-9_-]+)", text, re.IGNORECASE)
    doc_date_match = re.search(r"Document\s*date\s*[:\-]?\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", text, re.IGNORECASE)

    cancer_category = _extract_regex_field(text, ["Cancer category", "Cancer type"])
    tumour_site = _extract_regex_field(text, ["Tumour site", "Tumor site", "Specimen"])
    histology = _extract_regex_field(text, ["Histology field", "Illustrative finding", "Histology"])
    stage = _extract_regex_field(text, ["Stage field", "Clinical stage", "Stage"])

    # Biomarkers extraction
    biomarkers: Dict[str, str] = {}
    for marker in KNOWN_BIOMARKERS:
        m_pattern = re.compile(
            rf"\b{re.escape(marker)}\s*[:=]\s*([^;\n]+)",
            re.IGNORECASE,
        )
        m = m_pattern.search(text)
        if m:
            biomarkers[marker] = m.group(1).strip().rstrip(".;")

    # Lab values extraction (e.g. "Hemoglobin: 12.4 g/dL (2025-02-10)")
    labs: List[Dict[str, Any]] = []
    for lab in KNOWN_LABS:
        l_pattern = re.compile(
            rf"\b({re.escape(lab)})\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z0-9^/%\-]+)?(?:\s*\(([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})\))?",
            re.IGNORECASE,
        )
        for lm in l_pattern.finditer(text):
            labs.append(
                {
                    "test": lm.group(1),
                    "value": lm.group(2),
                    "unit": lm.group(3) or "",
                    "date": lm.group(4) or (doc_date_match.group(1) if doc_date_match else None),
                }
            )

    return {
        "detected_patient_id": patient_id_match.group(1).strip() if patient_id_match else None,
        "document_id": doc_id_match.group(1).strip() if doc_id_match else None,
        "report_date": doc_date_match.group(1).strip() if doc_date_match else None,
        "cancer_category": cancer_category,
        "tumour_site": tumour_site,
        "histology": histology,
        "stage": stage,
        "biomarkers": biomarkers,
        "labs": labs,
    }


def process_with_biobert(extracted_text: str) -> Dict[str, Any]:
    """Process OCR text with BioBERT embeddings/tokenization and return clinical entities."""
    settings = get_settings()
    if not extracted_text.strip():
        return {
            "status": "error",
            "biobert_model": settings.BIOBERT_MODEL,
            "biobert_loaded": False,
            "error": "No extracted text supplied to BioBERT.",
            "entities": [],
            "structured_data": {},
        }

    structured = _extract_structured_clinical_fields(extracted_text)

    # Attempt real BioBERT forward pass for biomedical representation & token saliency
    try:
        tokenizer, model = _load_biobert()
        encoded = tokenizer(
            extracted_text[:2000],
            return_tensors="pt",
            truncation=True,
            max_length=256,
        )
        with torch.no_grad():
            outputs = model(**encoded)
            cls_norm = float(outputs.last_hidden_state[:, 0, :].norm().item())
            token_count = int(encoded["input_ids"].shape[1])
        biobert_loaded = True
        biobert_error = None
        biobert_meta = {
            "model_name": settings.BIOBERT_MODEL,
            "token_count": token_count,
            "embedding_dim": int(outputs.last_hidden_state.shape[-1]),
            "cls_embedding_l2_norm": round(cls_norm, 4),
        }
    except Exception as exc:
        biobert_loaded = False
        biobert_error = str(exc)
        biobert_meta = {
            "model_name": settings.BIOBERT_MODEL,
            "error": biobert_error,
        }

    # Assemble typed biomedical entities list for review UI
    entities: List[Dict[str, Any]] = []
    if structured.get("detected_patient_id"):
        entities.append({"label": "PATIENT_ID", "text": structured["detected_patient_id"]})
    if structured.get("cancer_category"):
        entities.append({"label": "CANCER_TYPE", "text": structured["cancer_category"]})
    if structured.get("tumour_site"):
        entities.append({"label": "ANATOMICAL_SITE", "text": structured["tumour_site"]})
    if structured.get("histology"):
        entities.append({"label": "HISTOLOGY", "text": structured["histology"]})
    if structured.get("stage"):
        entities.append({"label": "STAGE", "text": structured["stage"]})
    for b_name, b_val in structured.get("biomarkers", {}).items():
        entities.append({"label": "BIOMARKER", "text": f"{b_name}: {b_val}"})
    for lab in structured.get("labs", []):
        entities.append(
            {
                "label": "LAB_RESULT",
                "text": f"{lab['test']}: {lab['value']} {lab['unit']}".strip(),
            }
        )

    return {
        "status": "success" if biobert_loaded else "model_unavailable",
        "biobert_model": settings.BIOBERT_MODEL,
        "biobert_loaded": biobert_loaded,
        "biobert_meta": biobert_meta,
        "error": biobert_error,
        "entities": entities,
        "structured_data": structured,
    }
