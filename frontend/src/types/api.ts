export type NavPageId =
  | 'dashboard'
  | 'patients'
  | 'digital-twins'
  | 'reports'
  | 'knowledge'
  | 'cancer-management'
  | 'predictions'
  | 'explainability'
  | 'monitoring'
  | 'anomalies'
  | 'chatbot'
  | 'settings'
  | 'accounts';

export interface AuthSession {
  access_token: string;
  role: 'admin' | 'patient';
  username: string;
  patient_id?: string | null;
}

export interface PatientAccountStatus {
  patient_id: string;
  username: string;
  is_active: boolean;
}

export interface PatientSummary {
  patient_id: string;
  age: number;
  sex: string;
  cancer_type: string;
  diagnosis_date: string;
  stage?: string | null;
  site?: string | null;
  histology?: string | null;
  is_synthetic: boolean;
  report_count: number;
  wearable_count: number;
  alert_count: number;
}

export interface Biomarker {
  biomarker_id: number;
  patient_id: string;
  name: string;
  value: string;
  date?: string | null;
  source_report_id?: number | null;
  is_synthetic?: boolean;
}

export interface ClinicalObservation {
  observation_id: number;
  patient_id: string;
  observation_type: string;
  value: string;
  unit?: string | null;
  reference_range?: string | null;
  observation_date?: string | null;
  source_report_id?: number | null;
}

export interface MedicalReport {
  report_id: number;
  patient_id: string;
  report_type: string;
  document_id?: string | null;
  file_name: string;
  file_path: string;
  source_origin: string;
  report_date?: string | null;
  upload_date: string;
  processing_status: string;
  processing_error?: string | null;
  is_synthetic: boolean;
}

export interface ReportExtraction {
  extraction_id: number;
  report_id: number;
  patient_id: string;
  ocr_engine: string;
  extracted_text: string;
  biobert_entities: Array<{ label: string; text: string }>;
  structured_data: Record<string, any>;
  model_status: Record<string, any>;
  approval_status: string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
}

export interface WearableReading {
  reading_id: number;
  patient_id: string;
  timestamp: string;
  heart_rate: number;
  spo2: number;
  steps: number;
  activity_minutes: number;
  data_source: string;
}

export interface AnomalyAlert {
  alert_id: number;
  patient_id: string;
  reading_id: number;
  anomaly_score: number;
  severity: string;
  reason: string;
  model_version: string;
  timestamp: string;
  acknowledged: boolean;
}

export interface DigitalTwin {
  patient_id: string;
  synthetic_notice: string;
  overview: Record<string, any>;
  clinical_profile: {
    symptoms: string[];
    medical_history: string[];
    biomarkers: Biomarker[];
    observations_and_labs: ClinicalObservation[];
  };
  medical_reports: Array<{
    report_id: number;
    report_type: string;
    document_id?: string | null;
    file_name: string;
    report_date?: string | null;
    upload_date: string;
    source_origin: string;
    processing_status: string;
    processing_error?: string | null;
    preview_url: string;
    extraction?: ReportExtraction | null;
  }>;
  treatment_and_followup: {
    treatments: Array<{
      treatment_id: number;
      event_date: string;
      event_type: string;
      description: string;
    }>;
    followups: Array<{
      followup_id: number;
      followup_date: string;
      description: string;
    }>;
    clinical_timeline: Array<{
      date: string;
      category: string;
      title: string;
      detail: string;
    }>;
  };
  predictions: {
    survival: Record<string, any>;
    recurrence: Record<string, any>;
  };
  explainability: {
    explanations: Array<Record<string, any>>;
  };
  monitoring: {
    data_source_label: string;
    reading_count: number;
    summary: Record<string, number | null>;
    readings: WearableReading[];
    anomaly_alerts: AnomalyAlert[];
  };
  chatbot_context_summary: Record<string, any>;
  last_updated: string;
}

export interface ChatResponse {
  patient_id?: string | null;
  session_id: string;
  query: string;
  query_route: string;
  evidence_summary: Record<string, any>;
  generated_answer: string;
  retrieved_sources: Array<{
    source_type: string;
    label: string;
    page?: number;
    patient_id?: string;
    excerpt: string;
  }>;
  disclaimer: string;
  created_at: string;
}
