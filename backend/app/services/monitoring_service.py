"""Wearable monitoring service and Isolation Forest anomaly alert generation."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.ml.anomaly_detection import (
    BluetoothEdgeAdapterStub,
    SimulatedCSVAdapter,
    detect_wearable_anomalies,
)
from app.models.entities import AnomalyAlert, WearableReading
from app.schemas.schemas import WearableReadingIn
from app.services.patient_service import get_patient_or_404


def get_patient_monitoring(db: Session, patient_id: str) -> Dict[str, Any]:
    """Return strictly patient-scoped simulated wearable readings and alerts."""
    pid = validate_patient_id(patient_id)
    get_patient_or_404(db, pid)

    readings = (
        db.query(WearableReading)
        .filter(WearableReading.patient_id == pid)
        .order_by(WearableReading.timestamp.asc())
        .all()
    )
    alerts = (
        db.query(AnomalyAlert)
        .filter(AnomalyAlert.patient_id == pid)
        .order_by(AnomalyAlert.timestamp.desc())
        .all()
    )

    return {
        "patient_id": pid,
        "sensor_adapter": SimulatedCSVAdapter().source_descriptor(),
        "future_edge_interface_fe03": BluetoothEdgeAdapterStub().source_descriptor(),
        "readings": readings,
        "anomalies": alerts,
    }


def add_wearable_reading(
    db: Session, patient_id: str, payload: WearableReadingIn
) -> WearableReading:
    """Persist a new wearable reading for a specific patient."""
    pid = validate_patient_id(patient_id)
    get_patient_or_404(db, pid)

    reading = WearableReading(
        patient_id=pid,
        timestamp=payload.timestamp,
        heart_rate=payload.heart_rate,
        spo2=payload.spo2,
        steps=payload.steps,
        activity_minutes=payload.activity_minutes,
        data_source=payload.data_source or "SIMULATED_NOT_DEVICE_MEASURED",
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return reading


def run_anomaly_detection_for_patient(
    db: Session, patient_id: str | None = None
) -> Dict[str, Any]:
    """Run Isolation Forest across cohort readings and store patient-linked alerts."""
    all_readings = db.query(WearableReading).order_by(WearableReading.timestamp.asc()).all()
    payload = [
        {
            "reading_id": r.reading_id,
            "patient_id": r.patient_id,
            "timestamp": r.timestamp,
            "heart_rate": r.heart_rate,
            "spo2": r.spo2,
            "steps": r.steps,
            "activity_minutes": r.activity_minutes,
        }
        for r in all_readings
    ]
    result = detect_wearable_anomalies(payload)

    target_pid = validate_patient_id(patient_id) if patient_id else None
    if target_pid:
        get_patient_or_404(db, target_pid)
    stored = 0
    for item in result["anomalies"]:
        if target_pid and item["patient_id"] != target_pid:
            continue
        existing = (
            db.query(AnomalyAlert)
            .filter(
                AnomalyAlert.patient_id == item["patient_id"],
                AnomalyAlert.reading_id == item["reading_id"],
            )
            .first()
        )
        if existing is None:
            db.add(
                AnomalyAlert(
                    patient_id=item["patient_id"],
                    reading_id=item["reading_id"],
                    anomaly_score=item["anomaly_score"],
                    severity=item["severity"],
                    reason=item["reason"],
                    model_version=item["model_version"],
                    timestamp=item["timestamp"],
                    acknowledged=False,
                )
            )
            stored += 1
    db.commit()

    filtered_alerts: List[AnomalyAlert]
    if target_pid:
        filtered_alerts = (
            db.query(AnomalyAlert)
            .filter(AnomalyAlert.patient_id == target_pid)
            .order_by(AnomalyAlert.timestamp.desc())
            .all()
        )
    else:
        filtered_alerts = (
            db.query(AnomalyAlert).order_by(AnomalyAlert.timestamp.desc()).all()
        )

    return {
        "model_version": result["model_version"],
        "total_scored": result.get("total_scored", 0),
        "new_alerts_stored": stored,
        "alerts": filtered_alerts,
    }


def list_all_anomalies(db: Session) -> List[AnomalyAlert]:
    """Return all stored anomaly alerts ordered most recent first."""
    return db.query(AnomalyAlert).order_by(AnomalyAlert.timestamp.desc()).all()


def acknowledge_anomaly(db: Session, alert_id: int) -> AnomalyAlert | None:
    """Acknowledge an anomaly alert."""
    alert = db.get(AnomalyAlert, alert_id)
    if alert is None:
        return None
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return alert
