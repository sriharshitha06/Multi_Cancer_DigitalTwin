"""Independent patient-centric Digital Twin builder and updater."""

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import validate_patient_id
from app.models.entities import (
    AnomalyAlert,
    Biomarker,
    ClinicalObservation,
    ExtractedReportData,
    FollowUpRecord,
    MedicalReport,
    RecurrencePrediction,
    ShapExplanation,
    SurvivalPrediction,
    TreatmentHistory,
    WearableReading,
)
from app.schemas.schemas import DigitalTwinOut, DigitalTwinUpdateRequest
from app.services.patient_service import get_patient_or_404


def build_patient_digital_twin(db: Session, patient_id: str) -> DigitalTwinOut:
    """Assemble the complete, strictly isolated Digital Twin for a single patient."""
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)

    biomarkers = (
        db.query(Biomarker)
        .filter(Biomarker.patient_id == pid)
        .order_by(Biomarker.biomarker_id.asc())
        .all()
    )
    observations = (
        db.query(ClinicalObservation)
        .filter(ClinicalObservation.patient_id == pid)
        .order_by(ClinicalObservation.observation_id.asc())
        .all()
    )
    reports = (
        db.query(MedicalReport)
        .filter(MedicalReport.patient_id == pid)
        .order_by(MedicalReport.upload_date.desc())
        .all()
    )
    extractions = (
        db.query(ExtractedReportData)
        .filter(ExtractedReportData.patient_id == pid)
        .order_by(ExtractedReportData.created_at.desc())
        .all()
    )
    extraction_by_report: Dict[int, ExtractedReportData] = {}
    for ext in extractions:
        if ext.report_id not in extraction_by_report:
            extraction_by_report[ext.report_id] = ext

    treatments = (
        db.query(TreatmentHistory)
        .filter(TreatmentHistory.patient_id == pid)
        .order_by(TreatmentHistory.event_date.asc())
        .all()
    )
    followups = (
        db.query(FollowUpRecord)
        .filter(FollowUpRecord.patient_id == pid)
        .order_by(FollowUpRecord.followup_date.asc())
        .all()
    )
    wearables = (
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
    latest_survival = (
        db.query(SurvivalPrediction)
        .filter(SurvivalPrediction.patient_id == pid)
        .order_by(SurvivalPrediction.created_at.desc())
        .first()
    )
    latest_recurrence = (
        db.query(RecurrencePrediction)
        .filter(RecurrencePrediction.patient_id == pid)
        .order_by(RecurrencePrediction.created_at.desc())
        .first()
    )
    shap_records = (
        db.query(ShapExplanation)
        .filter(ShapExplanation.patient_id == pid)
        .order_by(ShapExplanation.created_at.desc())
        .all()
    )

    # Consolidated timeline
    timeline: List[Dict[str, Any]] = [
        {
            "date": patient.diagnosis_date,
            "category": "diagnosis",
            "title": f"{patient.cancer_type} cancer diagnosis recorded",
            "detail": f"Stage: {patient.stage or 'Not recorded'} | Site: {patient.site or 'Not recorded'}",
        }
    ]
    for tr in treatments:
        timeline.append(
            {
                "date": tr.event_date,
                "category": "treatment",
                "title": tr.event_type,
                "detail": tr.description,
            }
        )
    for fu in followups:
        timeline.append(
            {
                "date": fu.followup_date,
                "category": "follow_up",
                "title": "Follow-up visit",
                "detail": fu.description,
            }
        )
    timeline.sort(key=lambda item: item["date"] or "")

    report_items: List[Dict[str, Any]] = []
    for rep in reports:
        ext = extraction_by_report.get(rep.report_id)
        report_items.append(
            {
                "report_id": rep.report_id,
                "report_type": rep.report_type,
                "document_id": rep.document_id,
                "file_name": rep.file_name,
                "report_date": rep.report_date,
                "upload_date": rep.upload_date.isoformat(),
                "source_origin": rep.source_origin,
                "processing_status": rep.processing_status,
                "processing_error": rep.processing_error,
                "preview_url": f"/api/reports/{rep.report_id}/file",
                "extraction": (
                    {
                        "extraction_id": ext.extraction_id,
                        "ocr_engine": ext.ocr_engine,
                        "extracted_text": ext.extracted_text,
                        "biobert_entities": ext.biobert_entities,
                        "structured_data": ext.structured_data,
                        "approval_status": ext.approval_status,
                        "model_status": ext.model_status,
                        "reviewed_by": ext.reviewed_by,
                    }
                    if ext
                    else None
                ),
            }
        )

    avg_hr = round(sum(w.heart_rate for w in wearables) / len(wearables), 1) if wearables else None
    avg_spo2 = round(sum(w.spo2 for w in wearables) / len(wearables), 1) if wearables else None
    avg_steps = round(sum(w.steps for w in wearables) / len(wearables)) if wearables else None
    avg_activity = (
        round(sum(w.activity_minutes for w in wearables) / len(wearables), 1) if wearables else None
    )

    synthetic_notice = (
        "SYNTHETIC DEMONSTRATION RECORD: All profiles, biomarkers, labs, reports, and simulated wearable readings are fictional demonstration data and must not be used for clinical decisions."
        if patient.is_synthetic
        else "Research Decision-Support Digital Twin: Verify all AI extractions and predictions clinically."
    )

    return DigitalTwinOut(
        patient_id=patient.patient_id,
        synthetic_notice=synthetic_notice,
        overview={
            "patient_id": patient.patient_id,
            "age": patient.age,
            "sex": patient.sex,
            "cancer_type": patient.cancer_type,
            "diagnosis_date": patient.diagnosis_date,
            "stage": patient.stage,
            "site": patient.site,
            "histology": patient.histology,
            "medical_history": patient.medical_history,
            "demographics": patient.demographics,
            "is_synthetic": patient.is_synthetic,
        },
        clinical_profile={
            "symptoms": patient.symptoms,
            "medical_history": patient.medical_history,
            "biomarkers": [
                {
                    "biomarker_id": b.biomarker_id,
                    "name": b.name,
                    "value": b.value,
                    "date": b.date,
                    "source_report_id": b.source_report_id,
                }
                for b in biomarkers
            ],
            "observations_and_labs": [
                {
                    "observation_id": o.observation_id,
                    "observation_type": o.observation_type,
                    "value": o.value,
                    "unit": o.unit,
                    "reference_range": o.reference_range,
                    "observation_date": o.observation_date,
                    "source_report_id": o.source_report_id,
                }
                for o in observations
            ],
        },
        medical_reports=report_items,
        treatment_and_followup={
            "treatments": [
                {
                    "treatment_id": t.treatment_id,
                    "event_date": t.event_date,
                    "event_type": t.event_type,
                    "description": t.description,
                    "source_report_id": t.source_report_id,
                }
                for t in treatments
            ],
            "followups": [
                {
                    "followup_id": f.followup_id,
                    "followup_date": f.followup_date,
                    "description": f.description,
                    "source_report_id": f.source_report_id,
                }
                for f in followups
            ],
            "clinical_timeline": timeline,
        },
        predictions={
            "survival": (
                {
                    "prediction_id": latest_survival.prediction_id,
                    "status": latest_survival.status,
                    "model_version": latest_survival.model_version,
                    "prediction_data": latest_survival.prediction_data,
                    "created_at": latest_survival.created_at.isoformat(),
                }
                if latest_survival
                else {
                    "status": "NOT_RUN",
                    "message": "No survival prediction has been executed for this patient yet.",
                }
            ),
            "recurrence": (
                {
                    "prediction_id": latest_recurrence.prediction_id,
                    "status": latest_recurrence.status,
                    "model_version": latest_recurrence.model_version,
                    "prediction_data": latest_recurrence.prediction_data,
                    "created_at": latest_recurrence.created_at.isoformat(),
                }
                if latest_recurrence
                else {
                    "status": "NOT_RUN",
                    "message": "No recurrence prediction has been executed for this patient yet.",
                }
            ),
        },
        explainability={
            "explanations": [
                {
                    "explanation_id": s.explanation_id,
                    "model_type": s.model_type,
                    "status": s.status,
                    "explanation_data": s.explanation_data,
                    "created_at": s.created_at.isoformat(),
                }
                for s in shap_records
            ]
        },
        monitoring={
            "data_source_label": "SIMULATED_NOT_DEVICE_MEASURED",
            "reading_count": len(wearables),
            "summary": {
                "avg_heart_rate_bpm": avg_hr,
                "avg_spo2_percent": avg_spo2,
                "avg_steps": avg_steps,
                "avg_activity_minutes": avg_activity,
            },
            "readings": [
                {
                    "reading_id": w.reading_id,
                    "timestamp": w.timestamp,
                    "heart_rate": w.heart_rate,
                    "spo2": w.spo2,
                    "steps": w.steps,
                    "activity_minutes": w.activity_minutes,
                    "data_source": w.data_source,
                }
                for w in wearables
            ],
            "anomaly_alerts": [
                {
                    "alert_id": a.alert_id,
                    "reading_id": a.reading_id,
                    "anomaly_score": a.anomaly_score,
                    "severity": a.severity,
                    "reason": a.reason,
                    "model_version": a.model_version,
                    "timestamp": a.timestamp,
                    "acknowledged": a.acknowledged,
                }
                for a in alerts
            ],
        },
        chatbot_context_summary={
            "patient_id": patient.patient_id,
            "cancer_type": patient.cancer_type,
            "biomarker_count": len(biomarkers),
            "observation_count": len(observations),
            "approved_extractions": sum(1 for e in extractions if e.approval_status == "approved"),
            "wearable_readings": len(wearables),
            "anomaly_alerts": len(alerts),
        },
        last_updated=datetime.now(timezone.utc).isoformat(),
    )


def update_patient_digital_twin(
    db: Session, patient_id: str, payload: DigitalTwinUpdateRequest
) -> DigitalTwinOut:
    """Explicitly update a patient's Digital Twin with new clinical records."""
    pid = validate_patient_id(patient_id)
    patient = get_patient_or_404(db, pid)

    if payload.stage is not None:
        patient.stage = payload.stage
    if payload.site is not None:
        patient.site = payload.site
    if payload.histology is not None:
        patient.histology = payload.histology
    if payload.symptoms is not None:
        patient.symptoms = payload.symptoms
    if payload.medical_history is not None:
        patient.medical_history = payload.medical_history

    if payload.new_observation:
        db.add(
            ClinicalObservation(
                patient_id=pid,
                observation_type=str(payload.new_observation.get("observation_type", "Clinical note")),
                value=str(payload.new_observation.get("value", "")),
                unit=payload.new_observation.get("unit"),
                reference_range=payload.new_observation.get("reference_range"),
                observation_date=payload.new_observation.get("observation_date"),
                is_synthetic=patient.is_synthetic,
            )
        )

    if payload.new_biomarker:
        db.add(
            Biomarker(
                patient_id=pid,
                name=str(payload.new_biomarker.get("name", "Biomarker")),
                value=str(payload.new_biomarker.get("value", "")),
                date=payload.new_biomarker.get("date"),
                is_synthetic=patient.is_synthetic,
            )
        )

    if payload.new_treatment:
        db.add(
            TreatmentHistory(
                patient_id=pid,
                event_date=str(payload.new_treatment.get("event_date", patient.diagnosis_date)),
                event_type=str(payload.new_treatment.get("event_type", "treatment_or_consultation")),
                description=str(payload.new_treatment.get("description", "")),
                is_synthetic=patient.is_synthetic,
            )
        )

    if payload.new_followup:
        db.add(
            FollowUpRecord(
                patient_id=pid,
                followup_date=str(payload.new_followup.get("followup_date", patient.diagnosis_date)),
                description=str(payload.new_followup.get("description", "")),
                is_synthetic=patient.is_synthetic,
            )
        )

    db.commit()
    return build_patient_digital_twin(db, pid)
