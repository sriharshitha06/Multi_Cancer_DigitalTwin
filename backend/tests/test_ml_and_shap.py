"""Unit tests for Isolation Forest anomalies, DeepSurv/XGBoost pipelines, and SHAP."""

import numpy as np
import pandas as pd
import pytest

from app.ml.anomaly_detection import detect_wearable_anomalies
from app.ml.deepsurv import (
    compute_concordance_index,
    get_deepsurv_status,
    predict_patient_survival,
    train_deepsurv_from_dataframe,
)
from app.ml.explainability import explain_deepsurv_for_patient, explain_xgboost_for_patient
from app.ml.feature_engineering import FEATURE_NAMES
from app.ml.xgboost_recurrence import (
    get_xgboost_status,
    predict_patient_recurrence,
    train_xgboost_from_dataframe,
)


def _synthetic_cohort_df(n: int = 48) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    data = {
        "age": rng.uniform(35, 78, n),
        "sex_female": rng.integers(0, 2, n).astype(float),
        "cancer_breast": np.zeros(n),
        "cancer_lung": np.ones(n),
        "cancer_oral": np.zeros(n),
        "cancer_cervical": np.zeros(n),
        "cancer_colon": np.zeros(n),
        "stage_ordinal": rng.integers(1, 5, n).astype(float),
        "hemoglobin_g_dl": rng.uniform(9.5, 14.5, n),
        "wbc_10e9_l": rng.uniform(4.0, 12.0, n),
        "platelets_10e9_l": rng.uniform(140.0, 380.0, n),
        "cea_ng_ml": rng.uniform(1.0, 22.0, n),
        "positive_biomarker_count": rng.integers(0, 4, n).astype(float),
        "symptom_count": rng.integers(1, 5, n).astype(float),
        "treatment_count": rng.integers(1, 4, n).astype(float),
    }
    df = pd.DataFrame(data)
    df["survival_time_days"] = rng.uniform(120, 1800, n)
    df["event_observed"] = rng.integers(0, 2, n)
    # Ensure both classes are present for stratified split
    rec = rng.integers(0, 2, n)
    rec[:12] = 0
    rec[12:24] = 1
    df["recurrence_event"] = rec
    return df


def test_isolation_forest_anomaly_detection(isolated_env):
    too_few = detect_wearable_anomalies(
        [{"reading_id": i, "patient_id": "P1", "timestamp": f"2025-01-0{i}", "heart_rate": 72, "spo2": 98, "steps": 4000, "activity_minutes": 30} for i in range(1, 4)]
    )
    assert too_few["anomalies"] == []

    readings = [
        {"reading_id": i, "patient_id": "P1", "timestamp": f"2025-01-{i:02d}", "heart_rate": 72 + (i % 3), "spo2": 98.0, "steps": 5200 + i * 20, "activity_minutes": 40}
        for i in range(1, 16)
    ]
    # Inject a clear outlier
    readings.append(
        {"reading_id": 99, "patient_id": "P1", "timestamp": "2025-01-20", "heart_rate": 148.0, "spo2": 86.0, "steps": 250, "activity_minutes": 2}
    )

    res = detect_wearable_anomalies(readings, contamination=0.12)
    assert res["total_scored"] == 16
    assert res["anomaly_count"] >= 1
    outlier_ids = {a["reading_id"] for a in res["anomalies"]}
    assert 99 in outlier_ids
    outlier = next(a for a in res["anomalies"] if a["reading_id"] == 99)
    assert "Low SpO2" in outlier["reason"]
    assert "Out-of-band heart rate" in outlier["reason"]


def test_untrained_and_trained_deepsurv_xgboost_and_shap(isolated_env):
    vec = np.array([55, 1, 0, 1, 0, 0, 0, 3, 11.2, 7.1, 220.0, 5.4, 2, 2, 2], dtype=np.float32)

    # 1. Untrained status must be honest and never fabricate numbers
    assert get_deepsurv_status()["trained"] is False
    assert get_xgboost_status()["trained"] is False

    ds_untrained = predict_patient_survival(vec)
    assert ds_untrained["status"] == "MODEL_NOT_TRAINED"
    assert ds_untrained["prediction_data"]["demonstration_mode"] is True
    assert ds_untrained["prediction_data"]["horizons"]["1_year"] is None

    xgb_untrained = predict_patient_recurrence(vec)
    assert xgb_untrained["status"] == "MODEL_NOT_TRAINED"
    assert xgb_untrained["prediction_data"]["recurrence_probability"] is None

    assert explain_deepsurv_for_patient(vec)["status"] == "MODEL_NOT_TRAINED"
    assert explain_xgboost_for_patient(vec)["status"] == "MODEL_NOT_TRAINED"

    # 2. Validation guard on insufficient cohort size
    small_df = _synthetic_cohort_df(10)
    with pytest.raises(ValueError):
        train_deepsurv_from_dataframe(small_df)
    with pytest.raises(ValueError):
        train_xgboost_from_dataframe(small_df)

    # 3. Train both models on isolated cohort
    cohort = _synthetic_cohort_df(48)
    ds_train = train_deepsurv_from_dataframe(cohort, epochs=12, cohort_name="unit_test_survival")
    assert ds_train["status"] == "TRAINED"
    assert 0.0 <= ds_train["metrics"]["test_c_index"] <= 1.0
    assert compute_concordance_index(np.array([10.0, 20.0]), np.array([1, 1]), np.array([2.0, 1.0])) == 1.0

    xgb_train = train_xgboost_from_dataframe(cohort, cohort_name="unit_test_recurrence")
    assert xgb_train["status"] == "TRAINED"
    assert 0.0 <= xgb_train["metrics"]["test_roc_auc"] <= 1.0

    # 4. Trained inference + genuine SHAP explanations
    ds_pred = predict_patient_survival(vec)
    assert ds_pred["status"] == "PREDICTED"
    assert ds_pred["prediction_data"]["demonstration_mode"] is False
    assert 0.0 <= ds_pred["prediction_data"]["horizons"]["1_year"] <= 1.0
    assert len(ds_pred["prediction_data"]["survival_curve"]) == 7

    xgb_pred = predict_patient_recurrence(vec)
    assert xgb_pred["status"] == "PREDICTED"
    assert 0.0 <= xgb_pred["prediction_data"]["recurrence_probability"] <= 1.0
    assert xgb_pred["prediction_data"]["risk_category"] in {"Low", "Moderate", "High"}

    xgb_shap = explain_xgboost_for_patient(vec)
    assert xgb_shap["status"] == "AVAILABLE"
    assert len(xgb_shap["explanation_data"]["contributions"]) == len(FEATURE_NAMES)
    assert len(xgb_shap["explanation_data"]["global_feature_importance"]) == len(FEATURE_NAMES)

    ds_shap = explain_deepsurv_for_patient(vec)
    assert ds_shap["status"] == "AVAILABLE"
    assert len(ds_shap["explanation_data"]["contributions"]) == len(FEATURE_NAMES)
    assert len(ds_shap["explanation_data"]["global_feature_importance"]) == len(FEATURE_NAMES)
