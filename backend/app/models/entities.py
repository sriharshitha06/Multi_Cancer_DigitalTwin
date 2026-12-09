"""Relational database models with strict patient_id foreign-key isolation."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Patient(Base):
    __tablename__ = "patients"

    patient_id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sex: Mapped[str] = mapped_column(String(32), nullable=False)
    cancer_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    diagnosis_date: Mapped[str] = mapped_column(String(32), nullable=False)
    stage: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    site: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    histology: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    demographics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    symptoms: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    medical_history: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    reports: Mapped[List["MedicalReport"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    extracted_reports: Mapped[List["ExtractedReportData"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    clinical_observations: Mapped[List["ClinicalObservation"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    biomarkers: Mapped[List["Biomarker"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    treatments: Mapped[List["TreatmentHistory"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    followups: Mapped[List["FollowUpRecord"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    wearable_readings: Mapped[List["WearableReading"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    anomaly_alerts: Mapped[List["AnomalyAlert"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    survival_predictions: Mapped[List["SurvivalPrediction"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    recurrence_predictions: Mapped[List["RecurrencePrediction"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    shap_explanations: Mapped[List["ShapExplanation"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    chatbot_messages: Mapped[List["ChatbotConversation"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class MedicalReport(Base):
    __tablename__ = "medical_reports"

    report_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    document_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    source_origin: Mapped[str] = mapped_column(String(64), default="uploaded", nullable=False)
    report_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    upload_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="reports")
    extractions: Mapped[List["ExtractedReportData"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class ExtractedReportData(Base):
    __tablename__ = "extracted_report_data"

    extraction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medical_reports.report_id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    ocr_engine: Mapped[str] = mapped_column(String(64), default="EasyOCR", nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    biobert_entities: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    structured_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    model_status: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    report: Mapped["MedicalReport"] = relationship(back_populates="extractions")
    patient: Mapped["Patient"] = relationship(back_populates="extracted_reports")


class ClinicalObservation(Base):
    __tablename__ = "clinical_observations"

    observation_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reference_range: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    observation_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_report_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("medical_reports.report_id", ondelete="SET NULL"), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="clinical_observations")


class Biomarker(Base):
    __tablename__ = "biomarkers"

    biomarker_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_report_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("medical_reports.report_id", ondelete="SET NULL"), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="biomarkers")


class TreatmentHistory(Base):
    __tablename__ = "treatment_history"

    treatment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_date: Mapped[str] = mapped_column(String(32), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), default="treatment_or_consultation", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_report_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("medical_reports.report_id", ondelete="SET NULL"), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="treatments")


class FollowUpRecord(Base):
    __tablename__ = "follow_up_records"

    followup_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    followup_date: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_report_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("medical_reports.report_id", ondelete="SET NULL"), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="followups")


class WearableReading(Base):
    __tablename__ = "wearable_readings"

    reading_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    timestamp: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    heart_rate: Mapped[float] = mapped_column(Float, nullable=False)
    spo2: Mapped[float] = mapped_column(Float, nullable=False)
    steps: Mapped[int] = mapped_column(Integer, nullable=False)
    activity_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    data_source: Mapped[str] = mapped_column(
        String(64), default="SIMULATED_NOT_DEVICE_MEASURED", nullable=False
    )

    patient: Mapped["Patient"] = relationship(back_populates="wearable_readings")
    anomaly_alerts: Mapped[List["AnomalyAlert"]] = relationship(
        back_populates="reading", cascade="all, delete-orphan"
    )


class AnomalyAlert(Base):
    __tablename__ = "anomaly_alerts"

    alert_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    reading_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("wearable_readings.reading_id", ondelete="CASCADE"), nullable=False, index=True
    )
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="moderate", nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="isolation_forest_v1", nullable=False)
    timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="anomaly_alerts")
    reading: Mapped["WearableReading"] = relationship(back_populates="anomaly_alerts")


class SurvivalPrediction(Base):
    __tablename__ = "survival_predictions"

    prediction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    prediction_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="survival_predictions")


class RecurrencePrediction(Base):
    __tablename__ = "recurrence_predictions"

    prediction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    prediction_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="recurrence_predictions")


class ShapExplanation(Base):
    __tablename__ = "shap_explanations"

    explanation_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="shap_explanations")


class ChatbotConversation(Base):
    __tablename__ = "chatbot_conversations"

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=True, index=True
    )
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    query_route: Mapped[str] = mapped_column(String(32), nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_sources: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    patient: Mapped[Optional["Patient"]] = relationship(back_populates="chatbot_messages")


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    doc_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    total_pages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_chunks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(128), nullable=False)
    ingestion_status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ingested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class UserAccount(Base):
    """Patient login credentials. Hospital staff use the configured shared admin login."""

    __tablename__ = "user_accounts"

    username: Mapped[str] = mapped_column(String(128), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="patient", nullable=False)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False, unique=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
