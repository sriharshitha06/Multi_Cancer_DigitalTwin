"""EasyOCR engine wrapper with lazy loading and explicit availability reporting."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.ocr.pdf_renderer import load_document_pages_as_images

logger = logging.getLogger(__name__)

_READER_INSTANCE: Optional[Any] = None
_READER_ERROR: Optional[str] = None


def get_easyocr_reader():
    """Return cached EasyOCR Reader or raise RuntimeError if unavailable."""
    global _READER_INSTANCE, _READER_ERROR
    if _READER_INSTANCE is not None:
        return _READER_INSTANCE
    try:
        import easyocr

        settings = get_settings()
        langs = [lang.strip() for lang in settings.OCR_LANGUAGES.split(",") if lang.strip()]
        _READER_INSTANCE = easyocr.Reader(langs or ["en"], gpu=False, verbose=False)
        _READER_ERROR = None
        return _READER_INSTANCE
    except Exception as exc:
        _READER_ERROR = str(exc)
        logger.exception("Failed to initialize EasyOCR reader: %s", exc)
        raise RuntimeError(f"EasyOCR initialization failed: {exc}") from exc


def run_easyocr(file_path: Path) -> Dict[str, Any]:
    """Extract text from a medical PDF or image using EasyOCR."""
    try:
        pages, source_kind = load_document_pages_as_images(file_path)
    except Exception as exc:
        return {
            "status": "error",
            "ocr_engine": "EasyOCR",
            "extracted_text": "",
            "pages_processed": 0,
            "mean_confidence": None,
            "error": f"Document rendering failed: {exc}",
        }

    try:
        reader = get_easyocr_reader()
    except Exception as exc:
        return {
            "status": "model_unavailable",
            "ocr_engine": "EasyOCR",
            "extracted_text": "",
            "pages_processed": len(pages),
            "mean_confidence": None,
            "error": str(exc),
        }

    page_texts: List[str] = []
    confidences: List[float] = []
    try:
        for idx, page_img in enumerate(pages, start=1):
            results = reader.readtext(page_img, detail=1, paragraph=False)
            lines: List[str] = []
            for _bbox, text, conf in results:
                cleaned = str(text).strip()
                if cleaned:
                    lines.append(cleaned)
                    confidences.append(float(conf))
            page_texts.append(f"--- Page {idx} ({source_kind}) ---\n" + "\n".join(lines))
    except Exception as exc:
        logger.exception("EasyOCR inference failed on %s: %s", file_path, exc)
        return {
            "status": "error",
            "ocr_engine": "EasyOCR",
            "extracted_text": "",
            "pages_processed": len(pages),
            "mean_confidence": None,
            "error": f"EasyOCR processing error: {exc}",
        }

    mean_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0
    return {
        "status": "success",
        "ocr_engine": "EasyOCR",
        "extracted_text": "\n\n".join(page_texts),
        "pages_processed": len(pages),
        "mean_confidence": mean_conf,
        "error": None,
    }
