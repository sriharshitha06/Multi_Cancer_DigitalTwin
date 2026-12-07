"""Prediction and SHAP explainability service respecting model training status."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.ml.deepsurv import get_deepsurv_status, predict_patient_survival
from app.ml.explainability import explain_deepsurv_for_patient, explain_xgboost_for_patient
from app.ml.feature_engineering import extract_patient_feature_dict, feature_dict_to_vector
from app.ml.xgboost_recurrence import get_xgboost_status, predict_patient_recurrence
from app.models.entities import RecurrencePrediction, ShapExplanation, SurvivalPrediction
from app.services.patient_service import get_patient_or_404


def run_survival_prediction_for_patient(db: Session, patient_id: str) -> Dict[str, Any]:
    """Prepare patient features, run DeepSurv inference (or report untrained status), and store record."""
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)
    feat_dict = extract_patient_feature_dict(db, patient)
    feat_vec, _ = feature_dict_to_vector(feat_dict)

    result = predict_patient_survival(feat_vec)
    record = SurvivalPrediction(
        patient_id=pid,
        status=result["status"],
        prediction_data=result["prediction_data"],
        model_version=result["model_version"],
    )
    db.add(record)

    shap_res = explain_deepsurv_for_patient(feat_vec)
    if shap_res["status"] == "AVAILABLE":
        db.add(
            ShapExplanation(
                patient_id=pid,
                model_type=shap_res["model_type"],
                status=shap_res["status"],
                explanation_data=shap_res["explanation_data"],
            )
        )

    db.commit()
    db.refresh(record)
    return {
        "prediction": record,
        "model_status": get_deepsurv_status(),
        "shap": shap_res,
    }


def run_recurrence_prediction_for_patient(db: Session, patient_id: str) -> Dict[str, Any]:
    """Prepare patient features, run XGBoost recurrence inference (or report untrained), and store record."""
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)
    feat_dict = extract_patient_feature_dict(db, patient)
    feat_vec, _ = feature_dict_to_vector(feat_dict)

    result = predict_patient_recurrence(feat_vec)
    record = RecurrencePrediction(
        patient_id=pid,
        status=result["status"],
        prediction_data=result["prediction_data"],
        model_version=result["model_version"],
    )
    db.add(record)

    shap_res = explain_xgboost_for_patient(feat_vec)
    if shap_res["status"] == "AVAILABLE":
        db.add(
            ShapExplanation(
                patient_id=pid,
                model_type=shap_res["model_type"],
                status=shap_res["status"],
                explanation_data=shap_res["explanation_data"],
            )
        )

    db.commit()
    db.refresh(record)
    return {
        "prediction": record,
        "model_status": get_xgboost_status(),
        "shap": shap_res,
    }


def get_patient_predictions(db: Session, patient_id: str) -> Dict[str, Any]:
    """Return survival and recurrence prediction history strictly for patient_id."""
    pid = validate_patient_id(patient_id)
    get_patient_or_404(db, pid)
    survival = (
        db.query(SurvivalPrediction)
        .filter(SurvivalPrediction.patient_id == pid)
        .order_by(SurvivalPrediction.created_at.desc())
        .all()
    )
    recurrence = (
        db.query(RecurrencePrediction)
        .filter(RecurrencePrediction.patient_id == pid)
        .order_by(RecurrencePrediction.created_at.desc())
        .all()
    )
    return {
        "patient_id": pid,
        "models_status": {
            "deepsurv": get_deepsurv_status(),
            "xgboost_recurrence": get_xgboost_status(),
        },
        "survival_predictions": survival,
        "recurrence_predictions": recurrence,
    }


def get_patient_explanations(db: Session, patient_id: str) -> Dict[str, Any]:
    """Return stored or on-demand SHAP explanations strictly for patient_id."""
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)
    stored: List[ShapExplanation] = (
        db.query(ShapExplanation)
        .filter(ShapExplanation.patient_id == pid)
        .order_by(ShapExplanation.created_at.desc())
        .all()
    )
    feat_vec, _ = feature_dict_to_vector(extract_patient_feature_dict(db, patient))
    live_xgb = explain_xgboost_for_patient(feat_vec)
    live_ds = explain_deepsurv_for_patient(feat_vec)
    return {
        "patient_id": pid,
        "stored_explanations": stored,
        "live_status": {
            "xgboost_recurrence": live_xgb,
            "deepsurv_survival": live_ds,
        },
    }
