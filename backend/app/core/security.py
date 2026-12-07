"""Security, path validation, and file upload sanitization utilities."""

import re
from pathlib import Path
from typing import Set

from fastapi import HTTPException, status

ALLOWED_REPORT_EXTENSIONS: Set[str] = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
SUPPORTED_CANCER_CATEGORIES: Set[str] = {"Breast", "Lung", "Oral", "Cervical", "Colon"}
PATIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,48}$")


def validate_patient_id(patient_id: str) -> str:
    """Validate patient_id format to prevent injection or path traversal."""
    cleaned = patient_id.strip()
    if not PATIENT_ID_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid patient_id format. Use 2-49 alphanumeric, underscore, or hyphen characters.",
        )
    return cleaned


def sanitize_filename(filename: str) -> str:
    """Return a safe filename stripped of directory components and unsafe characters."""
    base = Path(filename or "report.pdf").name
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not safe or safe in {".", ".."}:
        safe = "uploaded_report.pdf"
    return safe


def validate_report_upload(filename: str, content_size: int, max_size_mb: int) -> str:
    """Validate uploaded medical report extension and size."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_REPORT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_REPORT_EXTENSIONS)}",
        )
    max_bytes = max_size_mb * 1024 * 1024
    if content_size <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if content_size > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_size_mb} MB.",
        )
    return safe_name


def resolve_safe_path(base_dir: Path, relative_or_abs_path: str) -> Path:
    """Resolve a path and ensure it stays strictly inside an allowed base directory."""
    candidate = Path(relative_or_abs_path)
    resolved = candidate.resolve() if candidate.is_absolute() else (base_dir / candidate).resolve()
    base_resolved = base_dir.resolve()
    try:
        resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: resolved file path is outside allowed storage roots.",
        ) from exc
    return resolved
