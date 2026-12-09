"""Shared hospital-admin and individual patient authentication endpoints."""

import hmac

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import (
    Principal,
    demo_admin_password_allowed,
    get_current_user,
    hash_password,
    issue_token,
    verify_password,
)
from app.core.config import get_settings
from app.database.session import get_db
from app.models.entities import Patient, UserAccount
from app.schemas.schemas import (
    LoginRequest,
    LoginResponse,
    PatientAccountSetRequest,
    PatientAccountStatus,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    username = payload.username.strip()

    if username == settings.ADMIN_USERNAME:
        if len(settings.ADMIN_PASSWORD) < 12 and not demo_admin_password_allowed():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Set ADMIN_PASSWORD to at least 12 characters. The short demo default is allowed only when APP_ENV=development.",
            )
        if not hmac.compare_digest(payload.password, settings.ADMIN_PASSWORD):
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        principal = Principal(username=username, role="admin", credential_version=settings.ADMIN_PASSWORD)
    else:
        account = db.get(UserAccount, username)
        if account is None or not account.is_active or not verify_password(payload.password, account.password_hash):
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        if (
            get_settings().APP_ENV.lower() != "development"
            and account.patient_id
            and verify_password(account.patient_id, account.password_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This patient account still uses its development demo password. Hospital staff must set a new password before production sign-in.",
            )
        principal = Principal(
            username=account.username,
            role="patient",
            patient_id=account.patient_id,
            credential_version=account.password_hash,
        )

    return LoginResponse(
        access_token=issue_token(principal),
        role=principal.role,
        username=principal.username,
        patient_id=principal.patient_id,
    )


@router.get("/me")
def current_session(principal: Principal = Depends(get_current_user)):
    return {
        "role": principal.role,
        "username": principal.username,
        "patient_id": principal.patient_id,
    }


@router.get("/patient-accounts", response_model=list[PatientAccountStatus])
def list_patient_accounts(
    principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)
):
    if not principal.is_admin:
        raise HTTPException(status_code=403, detail="Hospital admin access required.")
    patients = db.query(Patient.patient_id).order_by(Patient.patient_id.asc()).all()
    accounts = {account.patient_id: account for account in db.query(UserAccount).all()}
    return [
        PatientAccountStatus(
            patient_id=patient_id,
            username=patient_id,
            is_active=bool(accounts.get(patient_id) and accounts[patient_id].is_active),
        )
        for (patient_id,) in patients
    ]


@router.put("/patient-accounts/{patient_id}", response_model=PatientAccountStatus)
def set_patient_account(
    patient_id: str,
    payload: PatientAccountSetRequest,
    principal: Principal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not principal.is_admin:
        raise HTTPException(status_code=403, detail="Hospital admin access required.")
    if patient_id == get_settings().ADMIN_USERNAME:
        raise HTTPException(status_code=409, detail="Patient ID conflicts with the hospital admin username.")
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    minimum_password_length = 2 if get_settings().APP_ENV.lower() == "development" else 12
    if len(payload.password) < minimum_password_length:
        raise HTTPException(
            status_code=422,
            detail=f"Passwords must be at least {minimum_password_length} characters in this environment.",
        )

    account = db.get(UserAccount, patient_id)
    if account is None:
        account = UserAccount(
            username=patient_id,
            password_hash=hash_password(payload.password),
            role="patient",
            patient_id=patient_id,
            is_active=payload.is_active,
        )
        db.add(account)
    else:
        account.password_hash = hash_password(payload.password)
        account.is_active = payload.is_active
    db.commit()
    return PatientAccountStatus(
        patient_id=patient_id, username=patient_id, is_active=account.is_active
    )
