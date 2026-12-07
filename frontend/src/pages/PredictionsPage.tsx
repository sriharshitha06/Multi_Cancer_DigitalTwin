import React from 'react';
import { BrainCircuit, Play, Upload } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { PatientSummary } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const PredictionsPage: React.FC<{
  patients: PatientSummary[];
  selectedPatientId: string;
  onSelectPatient: (pid: string) => void;
}> = ({ patients, selectedPatientId, onSelectPatient }) => {
  const [data, setData] = React.useState<any>(null);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [msg, setMsg] = React.useState<string | null>(null);
  const [survFile, setSurvFile] = React.useState<File | null>(null);
  const [recFile, setRecFile] = React.useState<File | null>(null);

  const load = React.useCallback(async () => {
    if (!selectedPatientId) return;
    const res = await api.getPatientPredictions(selectedPatientId);
    setData(res);
  }, [selectedPatientId]);

  React.useEffect(() => {
    load().catch((e) => setMsg(e.message));
  }, [load]);

  const handleRunSurvival = async () => {
    setBusy('survival');
    setMsg(null);
    try {
      await api.runSurvivalPrediction(selectedPatientId);
      await load();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setBusy(null);
    }
  };

  const handleRunRecurrence = async () => {
    setBusy('recurrence');
    setMsg(null);
    try {
      await api.runRecurrencePrediction(selectedPatientId);
      await load();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setBusy(null);
    }
  };

  const handleTrainSurvival = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!survFile) return;
    setBusy('train-surv');
    try {
      const res = await api.trainSurvivalModel('governed_survival_cohort', survFile);
      setMsg(`DeepSurv trained: ${res.model_version} (Test C-index: ${res.metrics.test_c_index})`);
      await load();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setBusy(null);
    }
  };

  const handleTrainRecurrence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recFile) return;
    setBusy('train-rec');
    try {
      const res = await api.trainRecurrenceModel('governed_recurrence_cohort', recFile);
      setMsg(`XGBoost trained: ${res.model_version} (Test ROC-AUC: ${res.metrics.test_roc_auc})`);
      await load();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setBusy(null);
    }
  };

  const latestSurvival = data?.survival_predictions?.[0];
  const latestRecurrence = data?.recurrence_predictions?.[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">AI Predictions — DeepSurv & XGBoost</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Synthetic demo patients are never used to train clinical outcomes. Untrained models clearly report demonstration status without fabricating percentages.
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

      {msg && (
        <div className="p-3 rounded-lg bg-slate-100 border border-slate-300 text-sm text-slate-800">
          {msg}
        </div>
      )}

      {data && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* DeepSurv Card */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <BrainCircuit className="w-5 h-5 text-indigo-600" />
                DeepSurv Survival Analysis
              </div>
              <StatusBadge status={data.models_status.deepsurv.status} />
            </div>
            <p className="text-xs text-slate-600">
              {data.models_status.deepsurv.message ||
                `Trained model ${data.models_status.deepsurv.model_version}`}
            </p>
            <button
              type="button"
              onClick={handleRunSurvival}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
            >
              <Play className="w-3.5 h-3.5" />
              Run Survival Inference for {selectedPatientId}
            </button>

            {latestSurvival && (
              <div className="space-y-3 pt-2 border-t border-slate-100">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold">Latest Status: {latestSurvival.status}</span>
                  <span className="text-slate-500">{latestSurvival.model_version}</span>
                </div>
                {latestSurvival.prediction_data?.survival_curve?.length > 0 ? (
                  <div className="h-48">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={latestSurvival.prediction_data.survival_curve}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="month" />
                        <YAxis domain={[0, 1]} />
                        <Tooltip />
                        <Line type="monotone" dataKey="survival_probability" stroke="#4f46e5" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <pre className="text-xs bg-slate-50 p-3 rounded-lg overflow-x-auto">
                    {JSON.stringify(latestSurvival.prediction_data, null, 2)}
                  </pre>
                )}
              </div>
            )}

            <form onSubmit={handleTrainSurvival} className="pt-3 border-t border-slate-100 space-y-2">
              <div className="text-xs font-semibold text-slate-700">
                Train DeepSurv on External Governed Cohort CSV
              </div>
              <div className="flex gap-2">
                <input
                  type="file"
                  accept=".csv"
                  onChange={(e) => setSurvFile(e.target.files?.[0] || null)}
                  className="text-xs flex-1"
                />
                <button
                  type="submit"
                  disabled={!survFile || busy !== null}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs disabled:opacity-50"
                >
                  <Upload className="w-3 h-3" />
                  Train
                </button>
              </div>
            </form>
          </div>

          {/* XGBoost Card */}
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <BrainCircuit className="w-5 h-5 text-teal-600" />
                XGBoost Recurrence Prediction
              </div>
              <StatusBadge status={data.models_status.xgboost_recurrence.status} />
            </div>
            <p className="text-xs text-slate-600">
              {data.models_status.xgboost_recurrence.message ||
                `Trained model ${data.models_status.xgboost_recurrence.model_version}`}
            </p>
            <button
              type="button"
              onClick={handleRunRecurrence}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-600 text-white text-xs font-medium hover:bg-teal-700"
            >
              <Play className="w-3.5 h-3.5" />
              Run Recurrence Inference for {selectedPatientId}
            </button>

            {latestRecurrence && (
              <div className="space-y-2 pt-2 border-t border-slate-100">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold">Latest Status: {latestRecurrence.status}</span>
                  <span className="text-slate-500">{latestRecurrence.model_version}</span>
                </div>
                <pre className="text-xs bg-slate-50 p-3 rounded-lg overflow-x-auto">
                  {JSON.stringify(latestRecurrence.prediction_data, null, 2)}
                </pre>
              </div>
            )}

            <form onSubmit={handleTrainRecurrence} className="pt-3 border-t border-slate-100 space-y-2">
              <div className="text-xs font-semibold text-slate-700">
                Train XGBoost on External Governed Cohort CSV
              </div>
              <div className="flex gap-2">
                <input
                  type="file"
                  accept=".csv"
                  onChange={(e) => setRecFile(e.target.files?.[0] || null)}
                  className="text-xs flex-1"
                />
                <button
                  type="submit"
                  disabled={!recFile || busy !== null}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs disabled:opacity-50"
                >
                  <Upload className="w-3 h-3" />
                  Train
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
