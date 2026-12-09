import React from 'react';
import { api } from '../services/api';
import { MedicalReport, PatientSummary } from '../types/api';
import { ReportWorkflowPanel } from '../components/ReportWorkflowPanel';

export const MedicalReportsPage: React.FC<{
  patients: PatientSummary[];
  selectedPatientId: string;
  onSelectPatient: (pid: string) => void;
  isAdmin: boolean;
}> = ({ patients, selectedPatientId, onSelectPatient, isAdmin }) => {
  const [reports, setReports] = React.useState<MedicalReport[]>([]);
  const [loading, setLoading] = React.useState(true);

  const load = React.useCallback(async () => {
    if (!selectedPatientId) return;
    setLoading(true);
    try {
      const data = await api.listPatientReports(selectedPatientId);
      setReports(data);
    } finally {
      setLoading(false);
    }
  }, [selectedPatientId]);

  React.useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Medical Report Processing</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Upload, preview PDFs, run EasyOCR + BioBERT extraction, and approve clinical entities into the Digital Twin.
          </p>
        </div>
        {isAdmin && <select
          value={selectedPatientId}
          onChange={(e) => onSelectPatient(e.target.value)}
          className="text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white font-medium"
        >
          {patients.map((p) => (
            <option key={p.patient_id} value={p.patient_id}>
              {p.patient_id} ({p.cancer_type})
            </option>
          ))}
        </select>}
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Loading patient reports...</div>
      ) : (
        <ReportWorkflowPanel
          patientId={selectedPatientId}
          reports={reports}
          onRefresh={load}
          isAdmin={isAdmin}
        />
      )}
    </div>
  );
};
