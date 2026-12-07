"""Isolation Forest anomaly detection for simulated wearable sensor monitoring."""

from abc import ABC, abstractmethod
from pathlib import Path
import pickle
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest

from app.core.config import get_settings

WEARABLE_FEATURES = ["heart_rate", "spo2", "steps", "activity_minutes"]


class SensorSourceAdapter(ABC):
    """Modular sensor abstraction supporting CSV simulation now and Edge/BLE in FE-03."""

    @abstractmethod
    def source_descriptor(self) -> Dict[str, Any]:
        """Describe provenance and simulation vs hardware status."""


class SimulatedCSVAdapter(SensorSourceAdapter):
    def source_descriptor(self) -> Dict[str, Any]:
        return {
            "adapter": "SimulatedCSVAdapter",
            "data_source": "SIMULATED_NOT_DEVICE_MEASURED",
            "is_live_device": False,
            "note": "Readings are simulated demonstration records from wearable_readings.csv.",
        }


class BluetoothEdgeAdapterStub(SensorSourceAdapter):
    """FE-03 future interface placeholder for wearable/Bluetooth edge inference."""

    def source_descriptor(self) -> Dict[str, Any]:
        return {
            "adapter": "BluetoothEdgeAdapterStub",
            "data_source": "UNCONNECTED_FUTURE_EXTENSION_FE03",
            "is_live_device": False,
            "implemented": False,
            "note": "Future enhancement FE-03 interface only; no live Bluetooth hardware connected.",
        }


def get_anomaly_model_path() -> Path:
    settings = get_settings()
    adir = settings.models_path / "anomaly_detection"
    adir.mkdir(parents=True, exist_ok=True)
    return adir / "isolation_forest.pkl"


def _describe_deviation(row: Dict[str, float], cohort_means: Dict[str, float]) -> str:
    reasons: List[str] = []
    if row["spo2"] < 95.0:
        reasons.append(f"Low SpO2 ({row['spo2']}%)")
    if row["heart_rate"] > 100.0 or row["heart_rate"] < 55.0:
        reasons.append(f"Out-of-band heart rate ({row['heart_rate']} bpm)")
    if abs(row["activity_minutes"] - cohort_means["activity_minutes"]) > 18.0:
        reasons.append(
            f"Activity shift ({row['activity_minutes']} min vs cohort mean {cohort_means['activity_minutes']:.1f})"
        )
    if not reasons:
        reasons.append("Multivariate Isolation Forest outlier across HR/SpO2/steps/activity")
    return "; ".join(reasons)


def detect_wearable_anomalies(
    readings: List[Dict[str, Any]], contamination: float = 0.12
) -> Dict[str, Any]:
    """Fit Isolation Forest on wearable feature vectors and score each reading."""
    if len(readings) < 5:
        return {
            "model_version": "isolation_forest_v1",
            "anomalies": [],
            "message": "At least 5 wearable readings are needed for Isolation Forest scoring.",
        }

    matrix = np.array(
        [[float(r[col]) for col in WEARABLE_FEATURES] for r in readings],
        dtype=np.float64,
    )
    clf = IsolationForest(
        n_estimators=150,
        contamination=contamination,
        random_state=42,
    )
    preds = clf.fit_predict(matrix)
    scores = clf.decision_function(matrix)

    model_path = get_anomaly_model_path()
    with model_path.open("wb") as fh:
        pickle.dump(clf, fh)

    cohort_means = {
        col: float(np.mean(matrix[:, idx])) for idx, col in enumerate(WEARABLE_FEATURES)
    }

    anomalies: List[Dict[str, Any]] = []
    for idx, r in enumerate(readings):
        is_outlier = int(preds[idx]) == -1
        score = float(scores[idx])
        if is_outlier:
            severity = "high" if score < -0.08 else "moderate"
            anomalies.append(
                {
                    "reading_id": r["reading_id"],
                    "patient_id": r["patient_id"],
                    "timestamp": r["timestamp"],
                    "anomaly_score": round(score, 4),
                    "severity": severity,
                    "reason": _describe_deviation(
                        {col: float(r[col]) for col in WEARABLE_FEATURES},
                        cohort_means,
                    ),
                    "model_version": "isolation_forest_v1",
                }
            )

    return {
        "model_version": "isolation_forest_v1",
        "total_scored": len(readings),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
    }
