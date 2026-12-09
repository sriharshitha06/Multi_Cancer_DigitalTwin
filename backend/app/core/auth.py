"""Password, token, and request authorization helpers."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import MedicalReport, Patient, UserAccount

TOKEN_TTL_SECONDS = 8 * 60 * 60
PASSWORD_ROUNDS = 310_000


def demo_admin_password_allowed() -> bool:
    settings = get_settings()
    return settings.APP_ENV.lower() == "development" and settings.ADMIN_PASSWORD == "admin"


def provision_development_patient_accounts(db: Session) -> int:
    """Create missing demo patient accounts using the patient ID as the initial password."""
    if get_settings().APP_ENV.lower() != "development":
        return 0

    existing_ids = {account.patient_id for account in db.query(UserAccount.patient_id).all()}
    created = 0
    patients = db.query(Patient.patient_id).order_by(Patient.patient_id.asc()).all()
    for (patient_id,) in patients:
        if patient_id in existing_ids or patient_id == get_settings().ADMIN_USERNAME:
            continue
        db.add(UserAccount(
            username=patient_id,
            password_hash=hash_password(patient_id),
            role="patient",
            patient_id=patient_id,
            is_active=True,
        ))
        created += 1
    if created:
        db.commit()
    return created


@dataclass(frozen=True)
class Principal:
    username: str
    role: str
    patient_id: Optional[str] = None
    credential_version: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ROUNDS)
    return f"pbkdf2_sha256${PASSWORD_ROUNDS}${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt, expected = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.urlsafe_b64decode(salt), int(rounds)
        )
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(expected))
    except (ValueError, TypeError):
        return False


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def issue_token(principal: Principal) -> str:
    settings = get_settings()
    header = _b64(b'{"alg":"HS256","typ":"JWT"}')
    claims = _b64(json.dumps({
        "sub": principal.username,
        "role": principal.role,
        "patient_id": principal.patient_id,
        "cv": _credential_fingerprint(principal.credential_version) if principal.credential_version else None,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header}.{claims}"
    signature = _b64(hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest())
    return f"{signing_input}.{signature}"


def _credential_fingerprint(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    key = get_settings().AUTH_SECRET_KEY.encode("utf-8")
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()


def _decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        header, claims, signature = token.split(".", 2)
        signing_input = f"{header}.{claims}"
        expected = _b64(hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("invalid signature")
        padded = claims + "=" * (-len(claims) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        if int(payload.get("exp", 0)) <= int(time.time()):
            raise ValueError("expired")
        return payload
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[Principal]:
    if request.url.path in {"/api/auth/login", "/api/health", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}:
        return None
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    claims = _decode_token(authorization[7:].strip())
    username = str(claims.get("sub", ""))
    role = str(claims.get("role", ""))
    settings = get_settings()
    if (
        role == "admin"
        and username == settings.ADMIN_USERNAME
        and (len(settings.ADMIN_PASSWORD) >= 12 or demo_admin_password_allowed())
        and hmac.compare_digest(str(claims.get("cv", "")), _credential_fingerprint(settings.ADMIN_PASSWORD) or "")
    ):
        return Principal(username=username, role="admin")
    account = db.get(UserAccount, username)
    if (
        role != "patient"
        or account is None
        or not account.is_active
        or account.role != "patient"
        or account.patient_id != claims.get("patient_id")
        or not hmac.compare_digest(
            str(claims.get("cv", "")), _credential_fingerprint(account.password_hash) or ""
        )
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is no longer valid.")
    return Principal(username=username, role="patient", patient_id=account.patient_id)


def authorize_request(
    request: Request,
    principal: Optional[Principal] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Restrict every API route by role, including routes addressed by record ID."""
    path = request.url.path
    method = request.method.upper()
    if principal is None:
        return
    if principal.is_admin:
        return

    patient_id = request.path_params.get("patient_id")
    if patient_id is not None:
        if patient_id != principal.patient_id:
            raise HTTPException(status_code=404, detail="Resource not found.")
        allowed_suffixes = (
            "/digital-twin", "/reports", "/monitoring", "/anomalies",
            "/predictions", "/explanations",
        )
        suffix = path.removeprefix(f"/api/patients/{patient_id}")
        allowed_read = path == f"/api/patients/{patient_id}" or suffix in allowed_suffixes
        allowed_upload = suffix == "/reports" and method == "POST"
        if (not allowed_read and not allowed_upload) or (method != "GET" and not allowed_upload):
            raise HTTPException(status_code=403, detail="This action is available to hospital staff only.")
        return

    report_id = request.path_params.get("report_id")
    if report_id is not None and method == "GET":
        report = db.get(MedicalReport, int(report_id))
        if report is not None and report.patient_id == principal.patient_id:
            return
        raise HTTPException(status_code=404, detail="Resource not found.")

    safe_get_paths = {
        "/api/dashboard/summary", "/api/patients", "/api/reports", "/api/cancer-management",
        "/api/anomalies", "/api/models/status", "/api/settings/system", "/api/future-enhancements",
        "/api/knowledge/status", "/api/knowledge/search", "/api/chat/history",
    }
    safe_get_prefixes = ("/api/knowledge/sections/",)
    if method == "GET" and (path in safe_get_paths or path.startswith(safe_get_prefixes)):
        return
    if path == "/api/chat" and method == "POST":
        return
    raise HTTPException(status_code=403, detail="This area is available to hospital staff only.")
