"""Structured Pydantic v2 schemas for patients, reports, Digital Twins, ML, monitoring, and RAG."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class PatientBase(BaseModel):
    age: int = Field(..., ge=0, le=120)
    sex: str = Field(..., min_length=1, max_length=32)
    cancer_type: str = Field(..., min_length=2, max_length=64)
    diagnosis_date: str = Field(..., min_length=4, max_length=32)
    stage: Optional[str] = None
    site: Optional[str] = None
    histology: Optional[str] = None
    demographics: Dict[str, Any] = Field(default_factory=dict)
    symptoms: List[str] = Field(default_factory=list)
    medical_history: List[str] = Field(default_factory=list)
    is_synthetic: bool = False


class PatientCreate(PatientBase):
    patient_id: str = Field(..., min_length=2, max_length=64)
    biomarkers: Dict[str, str] = Field(default_factory=dict)


class PatientUpdate(BaseModel):
    age: Optional[int] = Field(default=None, ge=0, le=120)
    sex: Optional[str] = None
    cancer_type: Optional[str] = None
    diagnosis_date: Optional[str] = None
    stage: Optional[str] = None
    site: Optional[str] = None
    histology: Optional[str] = None
    demographics: Optional[Dict[str, Any]] = None
    symptoms: Optional[List[str]] = None
    medical_history: Optional[List[str]] = None


class BiomarkerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    biomarker_id: int
    patient_id: str
    name: str
    value: str
    date: Optional[str] = None
    source_report_id: Optional[int] = None
    is_synthetic: bool


class ClinicalObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    observation_id: int
    patient_id: str
    observation_type: str
    value: str
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    observation_date: Optional[str] = None
    source_report_id: Optional[int] = None
    is_synthetic: bool


class TreatmentHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    treatment_id: int
    patient_id: str
    event_date: str
    event_type: str
    description: str
    source_report_id: Optional[int] = None
    is_synthetic: bool


class FollowUpRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    followup_id: int
    patient_id: str
    followup_date: str
    description: str
    source_report_id: Optional[int] = None
    is_synthetic: bool


class MedicalReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    report_id: int
    patient_id: str
    report_type: str
    document_id: Optional[str] = None
    file_name: str
    file_path: str
    source_origin: str
    report_date: Optional[str] = None
    upload_date: datetime
    processing_status: str
    processing_error: Optional[str] = None
    is_synthetic: bool


class ExtractedReportDataOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    extraction_id: int
    report_id: int
    patient_id: str
    ocr_engine: str
    extracted_text: str
    biobert_entities: List[Dict[str, Any]]
    structured_data: Dict[str, Any]
    model_status: Dict[str, Any]
    approval_status: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class ReportApprovalRequest(BaseModel):
    structured_data: Dict[str, Any]
    approval_status: str = Field(default="approved", pattern="^(approved|rejected|pending_review)$")
    reviewed_by: str = Field(default="researcher", min_length=1, max_length=128)
    apply_to_digital_twin: bool = True


class WearableReadingIn(BaseModel):
    timestamp: str
    heart_rate: float = Field(..., ge=20, le=250)
    spo2: float = Field(..., ge=50, le=100)
    steps: int = Field(..., ge=0, le=200000)
    activity_minutes: int = Field(..., ge=0, le=1440)
    data_source: str = "SIMULATED_NOT_DEVICE_MEASURED"


class WearableReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reading_id: int
    patient_id: str
    timestamp: str
    heart_rate: float
    spo2: float
    steps: int
    activity_minutes: int
    data_source: str


class AnomalyAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    alert_id: int
    patient_id: str
    reading_id: int
    anomaly_score: float
    severity: str
    reason: str
    model_version: str
    timestamp: str
    acknowledged: bool


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    prediction_id: int
    patient_id: str
    status: str
    prediction_data: Dict[str, Any]
    model_version: str
    created_at: datetime


class ShapExplanationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    explanation_id: int
    patient_id: str
    model_type: str
    status: str
    explanation_data: Dict[str, Any]
    created_at: datetime


class PatientSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    patient_id: str
    age: int
    sex: str
    cancer_type: str
    diagnosis_date: str
    stage: Optional[str] = None
    site: Optional[str] = None
    histology: Optional[str] = None
    is_synthetic: bool
    report_count: int = 0
    wearable_count: int = 0
    alert_count: int = 0


class PatientDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    patient_id: str
    age: int
    sex: str
    cancer_type: str
    diagnosis_date: str
    stage: Optional[str] = None
    site: Optional[str] = None
    histology: Optional[str] = None
    demographics: Dict[str, Any]
    symptoms: List[str]
    medical_history: List[str]
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime
    biomarkers: List[BiomarkerOut] = Field(default_factory=list)
    clinical_observations: List[ClinicalObservationOut] = Field(default_factory=list)
    treatments: List[TreatmentHistoryOut] = Field(default_factory=list)
    followups: List[FollowUpRecordOut] = Field(default_factory=list)
    reports: List[MedicalReportOut] = Field(default_factory=list)


class DigitalTwinOut(BaseModel):
    patient_id: str
    synthetic_notice: str
    overview: Dict[str, Any]
    clinical_profile: Dict[str, Any]
    medical_reports: List[Dict[str, Any]]
    treatment_and_followup: Dict[str, Any]
    predictions: Dict[str, Any]
    explainability: Dict[str, Any]
    monitoring: Dict[str, Any]
    chatbot_context_summary: Dict[str, Any]
    last_updated: str


class DigitalTwinUpdateRequest(BaseModel):
    stage: Optional[str] = None
    site: Optional[str] = None
    histology: Optional[str] = None
    symptoms: Optional[List[str]] = None
    medical_history: Optional[List[str]] = None
    new_observation: Optional[Dict[str, Any]] = None
    new_biomarker: Optional[Dict[str, str]] = None
    new_treatment: Optional[Dict[str, str]] = None
    new_followup: Optional[Dict[str, str]] = None


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    patient_id: Optional[str] = None
    session_id: str = Field(default="default-session", min_length=1, max_length=64)


class ChatResponse(BaseModel):
    patient_id: Optional[str] = None
    session_id: str
    query: str
    query_route: str
    evidence_summary: Dict[str, Any]
    generated_answer: str
    retrieved_sources: List[Dict[str, Any]]
    disclaimer: str
    created_at: datetime


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    patient_id: Optional[str] = None


class PatientAccountSetRequest(BaseModel):
    password: str = Field(..., min_length=2, max_length=256)
    is_active: bool = True


class PatientAccountStatus(BaseModel):
    patient_id: str
    username: str
    is_active: bool
