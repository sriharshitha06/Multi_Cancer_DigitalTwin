"""XGBoost cancer recurrence model training, evaluation, and inference interface."""

from datetime import datetime, timezone
import json
from pathlib import Path
import pickle
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.core.config import get_settings
from app.ml.feature_engineering import FEATURE_NAMES


def get_xgboost_artifact_paths() -> Tuple[Path, Path, Path]:
    settings = get_settings()
    rec_dir = settings.models_path / "recurrence"
    rec_dir.mkdir(parents=True, exist_ok=True)
    return (
        rec_dir / "xgboost_recurrence.json",
        rec_dir / "xgboost_preprocessor.pkl",
        rec_dir / "xgboost_metadata.json",
    )


def get_xgboost_status() -> Dict[str, Any]:
    """Return explicit readiness status of XGBoost recurrence model."""
    model_path, prep_path, meta_path = get_xgboost_artifact_paths()
    if model_path.exists() and prep_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return {"trained": True, "status": "TRAINED", **meta}
    return {
        "trained": False,
        "status": "MODEL_NOT_TRAINED",
        "demonstration_mode": True,
        "architecture": "XGBClassifier + StandardScaler",
        "required_columns": FEATURE_NAMES + ["recurrence_event"],
        "message": (
            "No clinically governed trained XGBoost recurrence model is available. "
            "Synthetic demonstration patients do not contain real recurrence outcomes and are not used for training."
        ),
    }


def train_xgboost_from_dataframe(
    df: pd.DataFrame,
    cohort_name: str = "external_governed_cohort",
) -> Dict[str, Any]:
    """Train, validate, and evaluate XGBoost recurrence classifier with separate splits."""
    required = set(FEATURE_NAMES + ["recurrence_event"])
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Training dataset missing required columns: {missing}")
    if len(df) < 30:
        raise ValueError("Recurrence cohort training requires at least 30 records.")

    X = df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    y = df["recurrence_event"].to_numpy(dtype=int)
    if len(np.unique(y)) < 2:
        raise ValueError("Recurrence training dataset must include both 0 and 1 outcome classes.")

    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.30, random_state=42, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, random_state=42, stratify=y_temp
    )

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    clf = XGBClassifier(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
    )
    clf.fit(X_train_s, y_train, eval_set=[(X_val_s, y_val)], verbose=False)

    test_prob = clf.predict_proba(X_test_s)[:, 1]
    test_pred = (test_prob >= 0.5).astype(int)
    val_prob = clf.predict_proba(X_val_s)[:, 1]

    metrics = {
        "val_roc_auc": round(float(roc_auc_score(y_val, val_prob)), 4),
        "test_roc_auc": round(float(roc_auc_score(y_test, test_prob)), 4),
        "test_accuracy": round(float(accuracy_score(y_test, test_pred)), 4),
        "test_f1": round(float(f1_score(y_test, test_pred, zero_division=0)), 4),
        "split_sizes": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
    }

    model_path, prep_path, meta_path = get_xgboost_artifact_paths()
    clf.save_model(str(model_path))
    with prep_path.open("wb") as fh:
        pickle.dump(
            {
                "scaler": scaler,
                "feature_names": FEATURE_NAMES,
                "background_sample": X_train_s[: min(50, len(X_train_s))],
            },
            fh,
        )

    version = f"xgboost-rec-v1-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    meta = {
        "model_version": version,
        "cohort_name": cohort_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "feature_names": FEATURE_NAMES,
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"status": "TRAINED", **meta}


def predict_patient_recurrence(feature_vector: np.ndarray) -> Dict[str, Any]:
    """Run XGBoost recurrence inference if trained; otherwise return honest untrained status."""
    model_path, prep_path, meta_path = get_xgboost_artifact_paths()
    if not model_path.exists() or not prep_path.exists() or not meta_path.exists():
        status_info = get_xgboost_status()
        return {
            "status": "MODEL_NOT_TRAINED",
            "model_version": "untrained-xgboost-interface",
            "prediction_data": {
                "demonstration_mode": True,
                "recurrence_probability": None,
                "risk_category": None,
                "message": status_info["message"],
                "architecture": status_info["architecture"],
                "input_features_prepared": dict(zip(FEATURE_NAMES, [float(v) for v in feature_vector])),
            },
        }

    clf = XGBClassifier()
    clf.load_model(str(model_path))
    with prep_path.open("rb") as fh:
        prep = pickle.load(fh)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    x_scaled = prep["scaler"].transform(feature_vector.reshape(1, -1))
    prob = float(clf.predict_proba(x_scaled)[0, 1])
    risk_band = "High" if prob >= 0.65 else ("Moderate" if prob >= 0.35 else "Low")

    return {
        "status": "PREDICTED",
        "model_version": meta["model_version"],
        "prediction_data": {
            "demonstration_mode": False,
            "recurrence_probability": round(prob, 4),
            "risk_category": risk_band,
            "cohort_metrics": meta["metrics"],
            "input_features": dict(zip(FEATURE_NAMES, [float(v) for v in feature_vector])),
        },
    }
