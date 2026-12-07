"""AI predictions (DeepSurv, XGBoost) and SHAP explainability endpoints."""

import io
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
import pandas as pd
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.ml.deepsurv import get_deepsurv_status, train_deepsurv_from_dataframe
from app.ml.xgboost_recurrence import get_xgboost_status, train_xgboost_from_dataframe
from app.schemas.schemas import PredictionOut
from app.services import prediction_service

router = APIRouter(tags=["AI Predictions & Explainability"])


@router.get("/api/models/status")
def models_status_endpoint():
    return {
        "deepsurv": get_deepsurv_status(),
        "xgboost_recurrence": get_xgboost_status(),
        "policy_note": (
            "The 10 synthetic demonstration patients are never used to train clinical survival or recurrence models."
        ),
    }


@router.post("/api/models/survival/train")
async def train_deepsurv_endpoint(
    cohort_name: str = "external_governed_cohort",
    epochs: int = 80,
    file: UploadFile = File(...),
):
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
        return train_deepsurv_from_dataframe(df, epochs=epochs, cohort_name=cohort_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/models/recurrence/train")
async def train_xgboost_endpoint(
    cohort_name: str = "external_governed_cohort",
    file: UploadFile = File(...),
):
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
        return train_xgboost_from_dataframe(df, cohort_name=cohort_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/patients/{patient_id}/predictions/survival")
def run_survival_prediction_endpoint(patient_id: str, db: Session = Depends(get_db)):
    res = prediction_service.run_survival_prediction_for_patient(db, patient_id)
    return {
        "prediction": PredictionOut.model_validate(res["prediction"]),
        "model_status": res["model_status"],
        "shap": res["shap"],
    }


@router.post("/api/patients/{patient_id}/predictions/recurrence")
def run_recurrence_prediction_endpoint(patient_id: str, db: Session = Depends(get_db)):
    res = prediction_service.run_recurrence_prediction_for_patient(db, patient_id)
    return {
        "prediction": PredictionOut.model_validate(res["prediction"]),
        "model_status": res["model_status"],
        "shap": res["shap"],
    }


@router.get("/api/patients/{patient_id}/predictions")
def get_patient_predictions_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return prediction_service.get_patient_predictions(db, patient_id)


@router.get("/api/patients/{patient_id}/explanations")
def get_patient_explanations_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return prediction_service.get_patient_explanations(db, patient_id)
