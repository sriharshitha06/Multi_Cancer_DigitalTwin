import React from 'react';
import { Activity, AlertTriangle, Plus } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { AnomalyAlert, PatientSummary, WearableReading } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const WearableMonitoringPage: React.FC<{
  patients: PatientSummary[];
  selectedPatientId: string;
  onSelectPatient: (pid: string) => void;
  isAdmin: boolean;
}> = ({ patients, selectedPatientId, onSelectPatient, isAdmin }) => {
  const [data, setData] = React.useState<{
    sensor_adapter: Record<string, any>;
    future_edge_interface_fe03: Record<string, any>;
    readings: WearableReading[];
    anomalies: AnomalyAlert[];
  } | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [newReading, setNewReading] = React.useState({
    heart_rate: 76,
    spo2: 97,
    steps: 3400,
    activity_minutes: 30,
  });

  const load = React.useCallback(async () => {
    if (!selectedPatientId) return;
    const res = await api.getPatientMonitoring(selectedPatientId);
    setData(res);
  }, [selectedPatientId]);

  React.useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  const handleDetect = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.detectPatientAnomalies(selectedPatientId);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleAddReading = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.addWearableReading(selectedPatientId, {
        timestamp: new Date().toISOString(),
        heart_rate: Number(newReading.heart_rate),
        spo2: Number(newReading.spo2),
        steps: Number(newReading.steps),
        activity_minutes: Number(newReading.activity_minutes),
        data_source: 'SIMULATED_NOT_DEVICE_MEASURED',
      });
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Wearable Monitoring (Simulated)</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Simulated daily telemetry from <code>Data/patient_dataset/wearable_readings.csv</code> scored with Isolation Forest.
          </p>
        </div>
        <div className="flex items-center gap-2">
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
          {isAdmin && <button
            type="button"
            onClick={handleDetect}
            disabled={busy}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700"
          >
            <AlertTriangle className="w-4 h-4" />
            Run Isolation Forest
          </button>}
        </div>
      </div>

      {error && <div className="p-3 bg-rose-50 text-rose-700 rounded-lg text-sm">{error}</div>}

      {data && (
        <>
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-900 flex flex-wrap justify-between gap-2">
            <span>
              <strong>Provenance:</strong> {data.sensor_adapter.data_source} — {data.sensor_adapter.note}
            </span>
            <span>
              <strong>FE-03 Interface:</strong> {data.future_edge_interface_fe03.note}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white border border-slate-200 rounded-xl p-5 h-72">
              <h3 className="text-sm font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <Activity className="w-4 h-4 text-rose-600" />
                Heart Rate & SpO2 Trends
              </h3>
              <ResponsiveContainer width="100%" height="88%">
                <LineChart data={data.readings}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="timestamp" tickFormatter={(v) => String(v).slice(5, 10)} tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="heart_rate" name="HR (bpm)" stroke="#e11d48" />
                  <Line type="monotone" dataKey="spo2" name="SpO2 (%)" stroke="#0284c7" />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-5 h-72">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Simulated Steps & Activity Minutes
              </h3>
              <ResponsiveContainer width="100%" height="88%">
                <BarChart data={data.readings}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="timestamp" tickFormatter={(v) => String(v).slice(5, 10)} tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="steps" name="Steps" fill="#0d9488" />
                  <Bar dataKey="activity_minutes" name="Activity (min)" fill="#6366f1" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Add Simulated Reading */}
          {isAdmin && <form
            onSubmit={handleAddReading}
            className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-end gap-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Heart Rate (bpm)</label>
              <input
                type="number"
                value={newReading.heart_rate}
                onChange={(e) => setNewReading({ ...newReading, heart_rate: Number(e.target.value) })}
                className="w-28 text-sm border border-slate-300 rounded-lg px-2.5 py-1.5"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">SpO2 (%)</label>
              <input
                type="number"
                value={newReading.spo2}
                onChange={(e) => setNewReading({ ...newReading, spo2: Number(e.target.value) })}
                className="w-24 text-sm border border-slate-300 rounded-lg px-2.5 py-1.5"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Steps</label>
              <input
                type="number"
                value={newReading.steps}
                onChange={(e) => setNewReading({ ...newReading, steps: Number(e.target.value) })}
                className="w-28 text-sm border border-slate-300 rounded-lg px-2.5 py-1.5"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Activity (min)</label>
              <input
                type="number"
                value={newReading.activity_minutes}
                onChange={(e) => setNewReading({ ...newReading, activity_minutes: Number(e.target.value) })}
                className="w-28 text-sm border border-slate-300 rounded-lg px-2.5 py-1.5"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
            >
              <Plus className="w-3.5 h-3.5" />
              Append Simulated Reading
            </button>
          </form>}

          {/* Historical Readings & Anomalies */}
          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">
              Patient Anomaly Alerts ({data.anomalies.length})
            </h3>
            {data.anomalies.length === 0 ? (
              <p className="text-sm text-slate-500">No anomaly alerts currently stored for {selectedPatientId}.</p>
            ) : (
              <div className="space-y-2">
                {data.anomalies.map((al) => (
                  <div key={al.alert_id} className="p-3 rounded-lg bg-rose-50 border border-rose-200 flex justify-between items-center text-sm">
                    <div>
                      <div className="font-semibold text-rose-900">{al.reason}</div>
                      <div className="text-xs text-rose-700">
                        {al.timestamp} · Score: {al.anomaly_score} · {al.model_version}
                      </div>
                    </div>
                    <StatusBadge status={al.severity} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
