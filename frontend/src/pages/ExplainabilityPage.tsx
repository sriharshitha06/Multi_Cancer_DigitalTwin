import React from 'react';
import { Sparkles } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { PatientSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const ExplainabilityPage: React.FC<{
  patients: PatientSummary[];
  selectedPatientId: string;
  onSelectPatient: (pid: string) => void;
}> = ({ patients, selectedPatientId, onSelectPatient }) => {
  const [data, setData] = React.useState<any>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!selectedPatientId) return;
    api
      .getPatientExplanations(selectedPatientId)
      .then(setData)
      .catch((e) => setError(e.message));
  }, [selectedPatientId]);

  const renderModelShap = (title: string, payload: any) => {
    const exp = payload?.explanation_data;
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold text-slate-900">
            <Sparkles className="w-4 h-4 text-indigo-600" />
            {title}
          </div>
          <StatusBadge status={payload?.status || 'MODEL_NOT_TRAINED'} />
        </div>

        {payload?.status !== 'AVAILABLE' ? (
          <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
            {exp?.message || 'Trained model required before real SHAP explanations can be generated.'}
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-lg">
              {exp.explanation_text}
            </p>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={exp.contributions.slice(0, 10)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="feature" width={140} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="shap_value" name="SHAP Contribution">
                    {exp.contributions.slice(0, 10).map((entry: any, idx: number) => (
                      <Cell key={idx} fill={entry.shap_value >= 0 ? '#e11d48' : '#0d9488'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Explainable AI (SHAP)</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Displays genuine SHAP feature contributions and global importance only when trained DeepSurv or XGBoost models exist.
          </p>
        </div>
        <select
          value={selectedPatientId}
          onChange={(e) => onSelectPatient(e.target.value)}
          className="text-sm border border-slate-300 rounded-lg px-3 py-2 bg-white font-medium"
        >
          {patients.map((p) => (
            <option key={p.patient_id} value={p.patient_id}>
              {p.patient_id} ({p.cancer_type})
            </option>
          ))}
        </select>
      </div>

      {error && <div className="p-3 bg-rose-50 text-rose-700 rounded-lg text-sm">{error}</div>}

      {data && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {renderModelShap('XGBoost Recurrence SHAP', data.live_status.xgboost_recurrence)}
          {renderModelShap('DeepSurv Survival SHAP', data.live_status.deepsurv_survival)}
        </div>
      )}
    </div>
  );
};
