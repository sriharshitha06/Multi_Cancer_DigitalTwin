"""Dashboard aggregation, system settings, and Future Enhancements (FE-01..FE-05) interfaces."""

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.auth import Principal, get_current_user
from app.database.session import get_db
from app.ml.deepsurv import get_deepsurv_status
from app.ml.xgboost_recurrence import get_xgboost_status
from app.models.entities import (
    AnomalyAlert,
    ChatbotConversation,
    ExtractedReportData,
    FollowUpRecord,
    MedicalReport,
    Patient,
    TreatmentHistory,
    WearableReading,
)
from app.services.knowledge_service import get_knowledge_status

router = APIRouter(tags=["Dashboard & System"])


@router.get("/api/dashboard/summary")
def dashboard_summary_endpoint(
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)
):
    patient_id = None if principal.is_admin else principal.patient_id

    def scoped(query, model):
        return query if patient_id is None else query.filter(model.patient_id == patient_id)

    total_patients = scoped(db.query(Patient), Patient).count()
    reports_uploaded = scoped(db.query(MedicalReport), MedicalReport).count()
    reports_processed = scoped(
        db.query(MedicalReport), MedicalReport
    )
    reports_processed = (
        reports_processed
        .filter(MedicalReport.processing_status.in_(["processed", "approved"]))
        .count()
    )
    extractions_approved = (
        scoped(db.query(ExtractedReportData), ExtractedReportData)
        .filter(ExtractedReportData.approval_status == "approved")
        .count()
    )
    monitoring_records = scoped(db.query(WearableReading), WearableReading).count()
    anomaly_alerts = scoped(db.query(AnomalyAlert), AnomalyAlert).count()

    dist_query = db.query(Patient.cancer_type, func.count(Patient.patient_id))
    if patient_id is not None:
        dist_query = dist_query.filter(Patient.patient_id == patient_id)
    dist_rows = (
        dist_query
        .group_by(Patient.cancer_type)
        .all()
    )
    cancer_distribution = [{"cancer_type": c, "count": cnt} for c, cnt in dist_rows]

    recent_reports = scoped(db.query(MedicalReport), MedicalReport).order_by(MedicalReport.upload_date.desc()).limit(5).all()
    recent_alerts = scoped(db.query(AnomalyAlert), AnomalyAlert).order_by(AnomalyAlert.timestamp.desc()).limit(5).all()
    recent_chats = (
        scoped(db.query(ChatbotConversation), ChatbotConversation)
        .order_by(ChatbotConversation.created_at.desc())
        .limit(5)
        .all()
    )

    recent_activity = []
    for rep in recent_reports:
        recent_activity.append(
            {
                "type": "report",
                "patient_id": rep.patient_id,
                "title": f"{rep.report_type.title()} report ({rep.file_name})",
                "status": rep.processing_status,
                "timestamp": rep.upload_date.isoformat(),
            }
        )
    for al in recent_alerts:
        recent_activity.append(
            {
                "type": "anomaly",
                "patient_id": al.patient_id,
                "title": f"Wearable anomaly ({al.severity}): {al.reason}",
                "status": "acknowledged" if al.acknowledged else "open",
                "timestamp": al.timestamp,
            }
        )
    for ch in recent_chats:
        recent_activity.append(
            {
                "type": "chat",
                "patient_id": ch.patient_id or "General",
                "title": f"RAG chat [{ch.query_route}]: {ch.query[:60]}",
                "status": "answered",
                "timestamp": ch.created_at.isoformat(),
            }
        )
    recent_activity.sort(key=lambda item: item["timestamp"], reverse=True)

    return {
        "metrics": {
            "total_patients": total_patients,
            "digital_twins_active": total_patients,
            "reports_uploaded": reports_uploaded,
            "reports_processed": reports_processed,
            "extractions_approved": extractions_approved,
            "monitoring_records": monitoring_records,
            "anomaly_alerts": anomaly_alerts,
            "treatment_events": scoped(db.query(TreatmentHistory), TreatmentHistory).count(),
            "followup_records": scoped(db.query(FollowUpRecord), FollowUpRecord).count(),
        },
        "cancer_distribution": cancer_distribution,
        "recent_activity": recent_activity[:10],
        "models_status": {
            "deepsurv": get_deepsurv_status(),
            "xgboost_recurrence": get_xgboost_status(),
        },
        "knowledge_status": get_knowledge_status(db),
        "synthetic_banner": (
            "Research & Educational Prototype: All preloaded patient records, reports, and wearable readings are synthetic demonstration data."
        ),
    }


@router.get("/api/settings/system")
def system_settings_endpoint():
    settings = get_settings()
    db_backend = "PostgreSQL" if settings.DATABASE_URL.startswith("postgresql") else "SQLite"
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_backend": db_backend,
        "biobert_model": settings.BIOBERT_MODEL,
        "embedding_model": settings.EMBEDDING_MODEL,
        "llm_provider": settings.LLM_PROVIDER,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
    }


@router.get("/api/future-enhancements")
def future_enhancements_endpoint():
    """Return preserved FE-01 through FE-05 architecture specifications (not active clinical features)."""
    return {
        "note": "Preserved architectural extension points; none of these future enhancements are claimed as active clinical functionality.",
        "enhancements": [
            {
                "id": "FE-01",
                "title": "Counterfactual Treatment Simulations",
                "status": "Planned Interface",
                "description": "Future Reinforcement Learning interface to simulate hypothetical treatment dosage/timeline changes against DeepSurv & XGBoost outputs.",
            },
            {
                "id": "FE-02",
                "title": "Multi-Omics and 3D Imaging Ingestion",
                "status": "Planned Interface",
                "description": "Future ingestion adapters for 3D DICOM CT/MRI imaging, Vision Transformers, and genomic NGS data.",
            },
            {
                "id": "FE-03",
                "title": "Edge AI Sensor Monitoring",
                "status": "Stub Adapter Ready (BluetoothEdgeAdapterStub)",
                "description": "Lightweight Isolation Forest execution interface prepared for future smartwatch/Bluetooth edge devices.",
            },
            {
                "id": "FE-04",
                "title": "Multi-Agent RAG Architecture",
                "status": "Planned Interface",
                "description": "Future agent separation atop the current LangChain RAG system for guideline retrieval, drug-interaction verification, and patient communication.",
            },
            {
                "id": "FE-05",
                "title": "Federated Learning and FHIR Interoperability",
                "status": "Planned Interface",
                "description": "Future extension points for privacy-preserving federated learning, HL7 FHIR bundles, and EHR FastAPI exchange.",
            },
        ],
    }
