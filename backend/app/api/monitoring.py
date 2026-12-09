"""Wearable monitoring and Isolation Forest anomaly detection endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.schemas.schemas import AnomalyAlertOut, WearableReadingIn, WearableReadingOut
from app.services import monitoring_service

router = APIRouter(tags=["Wearable Monitoring"])


@router.get("/api/patients/{patient_id}/monitoring")
def get_patient_monitoring_endpoint(patient_id: str, db: Session = Depends(get_db)):
    data = monitoring_service.get_patient_monitoring(db, patient_id)
    return {
        "patient_id": data["patient_id"],
        "sensor_adapter": data["sensor_adapter"],
        "future_edge_interface_fe03": data["future_edge_interface_fe03"],
        "readings": [WearableReadingOut.model_validate(r) for r in data["readings"]],
        "anomalies": [AnomalyAlertOut.model_validate(a) for a in data["anomalies"]],
    }


@router.post(
    "/api/patients/{patient_id}/monitoring",
    response_model=WearableReadingOut,
    status_code=status.HTTP_201_CREATED,
)
def add_wearable_reading_endpoint(
    patient_id: str, payload: WearableReadingIn, db: Session = Depends(get_db)
):
    return monitoring_service.add_wearable_reading(db, patient_id, payload)


@router.post("/api/patients/{patient_id}/anomalies/detect")
def detect_patient_anomalies_endpoint(patient_id: str, db: Session = Depends(get_db)):
    res = monitoring_service.run_anomaly_detection_for_patient(db, patient_id=patient_id)
    return {
        "model_version": res["model_version"],
        "total_scored": res["total_scored"],
        "new_alerts_stored": res["new_alerts_stored"],
        "alerts": [AnomalyAlertOut.model_validate(a) for a in res["alerts"]],
    }


@router.post("/api/anomalies/detect-all")
def detect_all_anomalies_endpoint(db: Session = Depends(get_db)):
    res = monitoring_service.run_anomaly_detection_for_patient(db, patient_id=None)
    return {
        "model_version": res["model_version"],
        "total_scored": res["total_scored"],
        "new_alerts_stored": res["new_alerts_stored"],
        "alerts": [AnomalyAlertOut.model_validate(a) for a in res["alerts"]],
    }


@router.get("/api/patients/{patient_id}/anomalies", response_model=List[AnomalyAlertOut])
def get_patient_anomalies_endpoint(patient_id: str, db: Session = Depends(get_db)):
    return monitoring_service.get_patient_monitoring(db, patient_id)["anomalies"]


@router.get("/api/anomalies", response_model=List[AnomalyAlertOut])
def list_all_anomalies_endpoint(
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)
):
    query = db.query(AnomalyAlert).order_by(AnomalyAlert.timestamp.desc())
    if not principal.is_admin:
        query = query.filter(AnomalyAlert.patient_id == principal.patient_id)
    return query.all()


@router.post("/api/anomalies/{alert_id}/acknowledge", response_model=AnomalyAlertOut)
def acknowledge_anomaly_endpoint(alert_id: int, db: Session = Depends(get_db)):
    alert = monitoring_service.acknowledge_anomaly(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"Anomaly alert {alert_id} not found.")
    return alert
