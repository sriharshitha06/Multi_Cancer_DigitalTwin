import React from 'react';
import { AlertTriangle, Check } from 'lucide-react';
import { api } from '../services/api';
import { AnomalyAlert } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const AnomalyAlertsPage: React.FC<{ onOpenTwin: (pid: string) => void }> = ({
  onOpenTwin,
}) => {
  const [alerts, setAlerts] = React.useState<AnomalyAlert[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    const res = await api.listAllAnomalies();
    setAlerts(res);
  }, []);

  React.useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  const handleScanAll = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.detectAllAnomalies();
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleAck = async (alertId: number) => {
    await api.acknowledgeAnomaly(alertId);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Anomaly Alerts</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            Cohort-wide Isolation Forest outliers detected across simulated wearable telemetry.
          </p>
        </div>
        <button
          type="button"
          onClick={handleScanAll}
          disabled={busy}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-rose-600 text-white text-sm font-medium hover:bg-rose-700"
        >
          <AlertTriangle className="w-4 h-4" />
          {busy ? 'Scoring Cohort...' : 'Run Isolation Forest on All Patients'}
        </button>
      </div>

      {error && <div className="p-3 bg-rose-50 text-rose-700 rounded-lg text-sm">{error}</div>}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Patient</th>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">Score</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {alerts.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No anomaly alerts recorded yet. Click "Run Isolation Forest on All Patients" to score readings.
                </td>
              </tr>
            ) : (
              alerts.map((al) => (
                <tr key={al.alert_id}>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => onOpenTwin(al.patient_id)}
                      className="font-mono font-semibold text-teal-700 hover:underline"
                    >
                      {al.patient_id}
                    </button>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{al.timestamp}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={al.severity} />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{al.anomaly_score}</td>
                  <td className="px-4 py-3 text-slate-700">{al.reason}</td>
                  <td className="px-4 py-3 text-right">
                    {al.acknowledged ? (
                      <StatusBadge status="approved" label="Acknowledged" />
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleAck(al.alert_id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-300 text-xs font-medium hover:bg-slate-50"
                      >
                        <Check className="w-3 h-3" />
                        Acknowledge
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
