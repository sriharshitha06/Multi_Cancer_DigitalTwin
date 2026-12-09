import {
  AuthSession,
  AnomalyAlert,
  ChatResponse,
  DigitalTwin,
  MedicalReport,
  PatientSummary,
  WearableReading,
} from '../types/api';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers || {});
  const token = localStorage.getItem('multi-cancer-access-token');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || JSON.stringify(err);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    request<AuthSession>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    }),
  getSession: () => request<Omit<AuthSession, 'access_token'>>('/api/auth/me'),
  listPatientAccounts: () => request<import('../types/api').PatientAccountStatus[]>('/api/auth/patient-accounts'),
  setPatientAccount: (patientId: string, password: string, isActive = true) =>
    request<import('../types/api').PatientAccountStatus>(`/api/auth/patient-accounts/${encodeURIComponent(patientId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password, is_active: isActive }),
    }),
  getReportPreviewUrl: async (reportId: number) => {
    const headers = new Headers();
    const token = localStorage.getItem('multi-cancer-access-token');
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(`/api/reports/${reportId}/file`, { headers });
    if (!response.ok) throw new Error(`Unable to open report preview (HTTP ${response.status}).`);
    return URL.createObjectURL(await response.blob());
  },

  // Dashboard & System
  getDashboardSummary: () => request<any>('/api/dashboard/summary'),
  getSystemSettings: () => request<any>('/api/settings/system'),
  getFutureEnhancements: () => request<any>('/api/future-enhancements'),

  // Patients
  listPatients: (params?: { search?: string; cancer_type?: string }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.cancer_type && params.cancer_type !== 'All') qs.set('cancer_type', params.cancer_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<PatientSummary[]>(`/api/patients${suffix}`);
  },
  getPatient: (patientId: string) => request<any>(`/api/patients/${encodeURIComponent(patientId)}`),
  createPatient: (payload: any) =>
    request<any>('/api/patients', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updatePatient: (patientId: string, payload: any) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Digital Twin
  getDigitalTwin: (patientId: string) =>
    request<DigitalTwin>(`/api/patients/${encodeURIComponent(patientId)}/digital-twin`),
  updateDigitalTwin: (patientId: string, payload: any) =>
    request<DigitalTwin>(`/api/patients/${encodeURIComponent(patientId)}/digital-twin/update`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Medical Reports
  listAllReports: () => request<MedicalReport[]>('/api/reports'),
  listPatientReports: (patientId: string) =>
    request<MedicalReport[]>(`/api/patients/${encodeURIComponent(patientId)}/reports`),
  getReportDetail: (reportId: number) => request<any>(`/api/reports/${reportId}`),
  uploadReport: (patientId: string, reportType: string, reportDate: string, file: File) => {
    const form = new FormData();
    form.append('report_type', reportType);
    if (reportDate) form.append('report_date', reportDate);
    form.append('file', file);
    return request<MedicalReport>(`/api/patients/${encodeURIComponent(patientId)}/reports`, {
      method: 'POST',
      body: form,
    });
  },
  processReport: (reportId: number) =>
    request<any>(`/api/reports/${reportId}/process`, { method: 'POST' }),
  approveReport: (reportId: number, payload: any) =>
    request<any>(`/api/reports/${reportId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  // Knowledge Base & Cancer Management
  getKnowledgeStatus: () => request<any>('/api/knowledge/status'),
  ingestKnowledge: (forceRebuild = false) =>
    request<any>(`/api/knowledge/ingest?force_rebuild=${forceRebuild}`, { method: 'POST' }),
  getKnowledgeSections: (cancerType: string) =>
    request<any>(`/api/knowledge/sections/${encodeURIComponent(cancerType)}`),
  searchKnowledge: (q: string, cancerType?: string) => {
    const qs = new URLSearchParams({ q });
    if (cancerType && cancerType !== 'All') qs.set('cancer_type', cancerType);
    return request<any>(`/api/knowledge/search?${qs.toString()}`);
  },
  getCancerManagement: () => request<any>('/api/cancer-management'),

  // Predictions & SHAP
  getModelsStatus: () => request<any>('/api/models/status'),
  runSurvivalPrediction: (patientId: string) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}/predictions/survival`, {
      method: 'POST',
    }),
  runRecurrencePrediction: (patientId: string) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}/predictions/recurrence`, {
      method: 'POST',
    }),
  getPatientPredictions: (patientId: string) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}/predictions`),
  getPatientExplanations: (patientId: string) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}/explanations`),
  trainSurvivalModel: (cohortName: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<any>(`/api/models/survival/train?cohort_name=${encodeURIComponent(cohortName)}`, {
      method: 'POST',
      body: form,
    });
  },
  trainRecurrenceModel: (cohortName: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<any>(`/api/models/recurrence/train?cohort_name=${encodeURIComponent(cohortName)}`, {
      method: 'POST',
      body: form,
    });
  },

  // Wearable Monitoring & Anomalies
  getPatientMonitoring: (patientId: string) =>
    request<{
      patient_id: string;
      sensor_adapter: Record<string, any>;
      future_edge_interface_fe03: Record<string, any>;
      readings: WearableReading[];
      anomalies: AnomalyAlert[];
    }>(`/api/patients/${encodeURIComponent(patientId)}/monitoring`),
  addWearableReading: (patientId: string, payload: any) =>
    request<WearableReading>(`/api/patients/${encodeURIComponent(patientId)}/monitoring`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  detectPatientAnomalies: (patientId: string) =>
    request<any>(`/api/patients/${encodeURIComponent(patientId)}/anomalies/detect`, {
      method: 'POST',
    }),
  detectAllAnomalies: () => request<any>('/api/anomalies/detect-all', { method: 'POST' }),
  listAllAnomalies: () => request<AnomalyAlert[]>('/api/anomalies'),
  acknowledgeAnomaly: (alertId: number) =>
    request<AnomalyAlert>(`/api/anomalies/${alertId}/acknowledge`, { method: 'POST' }),

  // RAG Chatbot
  sendChat: (payload: { query: string; patient_id?: string | null; session_id?: string }) =>
    request<ChatResponse>('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getChatHistory: (patientId?: string | null) => {
    const qs = patientId ? `?patient_id=${encodeURIComponent(patientId)}` : '';
    return request<any[]>(`/api/chat/history${qs}`);
  },
};
