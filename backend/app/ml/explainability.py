"""SHAP explainability for trained XGBoost recurrence and DeepSurv survival models."""

import json
import pickle
from typing import Any, Dict, List

import numpy as np
import shap
import torch
from xgboost import XGBClassifier

from app.ml.deepsurv import DeepSurvNet, get_deepsurv_artifact_paths
from app.ml.feature_engineering import FEATURE_NAMES
from app.ml.xgboost_recurrence import get_xgboost_artifact_paths


def _build_shap_payload(
    model_name: str,
    model_version: str,
    base_value: float,
    shap_values: np.ndarray,
    feature_vector: np.ndarray,
    global_importance: List[Dict[str, Any]],
) -> Dict[str, Any]:
    contributions = []
    for idx, fname in enumerate(FEATURE_NAMES):
        sval = float(shap_values[idx])
        fval = float(feature_vector[idx])
        direction = "increased" if sval > 0 else ("decreased" if sval < 0 else "neutral")
        contributions.append(
            {
                "feature": fname,
                "feature_value": round(fval, 4),
                "shap_value": round(sval, 5),
                "abs_shap": round(abs(sval), 5),
                "direction": direction,
            }
        )
    contributions.sort(key=lambda item: item["abs_shap"], reverse=True)

    top_pos = [c for c in contributions if c["shap_value"] > 0][:3]
    top_neg = [c for c in contributions if c["shap_value"] < 0][:3]
    summary_parts = []
    if top_pos:
        summary_parts.append(
            "Features increasing predicted risk: "
            + ", ".join(f"{c['feature']} ({c['shap_value']:+.4f})" for c in top_pos)
        )
    if top_neg:
        summary_parts.append(
            "Features decreasing predicted risk: "
            + ", ".join(f"{c['feature']} ({c['shap_value']:+.4f})" for c in top_neg)
        )

    return {
        "model_name": model_name,
        "model_version": model_version,
        "base_value": round(float(base_value), 5),
        "prediction_value": round(float(base_value + float(np.sum(shap_values))), 5),
        "contributions": contributions,
        "global_feature_importance": global_importance,
        "explanation_text": "; ".join(summary_parts) if summary_parts else "No significant feature shifts.",
    }


def explain_xgboost_for_patient(feature_vector: np.ndarray) -> Dict[str, Any]:
    """Compute real TreeExplainer SHAP values when a trained XGBoost model exists."""
    model_path, prep_path, meta_path = get_xgboost_artifact_paths()
    if not model_path.exists() or not prep_path.exists() or not meta_path.exists():
        return {
            "status": "MODEL_NOT_TRAINED",
            "model_type": "xgboost_recurrence",
            "explanation_data": {
                "message": "SHAP explanations require a trained XGBoost recurrence model. No fake SHAP values are generated."
            },
        }

    clf = XGBClassifier()
    clf.load_model(str(model_path))
    with prep_path.open("rb") as fh:
        prep = pickle.load(fh)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    x_scaled = prep["scaler"].transform(feature_vector.reshape(1, -1))
    explainer = shap.TreeExplainer(clf)
    sv = explainer.shap_values(x_scaled)
    if isinstance(sv, list):
        sv_row = np.asarray(sv[1][0], dtype=float)
        base_val = float(explainer.expected_value[1])
    else:
        sv_row = np.asarray(sv[0], dtype=float)
        base_val = float(np.atleast_1d(explainer.expected_value)[0])

    # Global importance from training background sample
    bg = prep.get("background_sample")
    global_imp: List[Dict[str, Any]] = []
    if bg is not None and len(bg) > 0:
        bg_sv = explainer.shap_values(bg)
        bg_arr = np.asarray(bg_sv[1] if isinstance(bg_sv, list) else bg_sv, dtype=float)
        mean_abs = np.mean(np.abs(bg_arr), axis=0)
        global_imp = sorted(
            [
                {"feature": FEATURE_NAMES[i], "mean_abs_shap": round(float(mean_abs[i]), 5)}
                for i in range(len(FEATURE_NAMES))
            ],
            key=lambda d: d["mean_abs_shap"],
            reverse=True,
        )

    return {
        "status": "AVAILABLE",
        "model_type": "xgboost_recurrence",
        "explanation_data": _build_shap_payload(
            model_name="XGBoost Recurrence Classifier",
            model_version=meta["model_version"],
            base_value=base_val,
            shap_values=sv_row,
            feature_vector=feature_vector,
            global_importance=global_imp,
        ),
    }


def explain_deepsurv_for_patient(feature_vector: np.ndarray) -> Dict[str, Any]:
    """Compute real SHAP values for trained DeepSurv survival log-risk output."""
    ckpt_path, meta_path = get_deepsurv_artifact_paths()
    if not ckpt_path.exists() or not meta_path.exists():
        return {
            "status": "MODEL_NOT_TRAINED",
            "model_type": "deepsurv_survival",
            "explanation_data": {
                "message": "SHAP explanations require a trained DeepSurv survival model. No fake SHAP values are generated."
            },
        }

    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    mean = np.array(ckpt["scaler_mean"], dtype=np.float32)
    scale = np.where(np.array(ckpt["scaler_scale"], dtype=np.float32) == 0, 1.0, ckpt["scaler_scale"])
    x_scaled = ((feature_vector - mean) / scale).reshape(1, -1)

    model = DeepSurvNet(in_features=len(FEATURE_NAMES))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    def _predict_fn(arr: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            return model(torch.tensor(arr, dtype=torch.float32)).numpy()

    bg = np.array(ckpt["background_sample"], dtype=np.float32)
    explainer = shap.KernelExplainer(_predict_fn, bg[: min(25, len(bg))])
    sv = np.asarray(explainer.shap_values(x_scaled, nsamples=100)[0], dtype=float)
    base_val = float(np.atleast_1d(explainer.expected_value)[0])

    bg_sv = np.asarray(explainer.shap_values(bg[: min(15, len(bg))], nsamples=60), dtype=float)
    mean_abs = np.mean(np.abs(bg_sv), axis=0)
    global_imp = sorted(
        [
            {"feature": FEATURE_NAMES[i], "mean_abs_shap": round(float(mean_abs[i]), 5)}
            for i in range(len(FEATURE_NAMES))
        ],
        key=lambda d: d["mean_abs_shap"],
        reverse=True,
    )

    return {
        "status": "AVAILABLE",
        "model_type": "deepsurv_survival",
        "explanation_data": _build_shap_payload(
            model_name="DeepSurv Cox Neural Survival",
            model_version=meta["model_version"],
            base_value=base_val,
            shap_values=sv,
            feature_vector=feature_vector,
            global_importance=global_imp,
        ),
    }
