import React from 'react';
import {
  Activity,
  Bot,
  BrainCircuit,
  Calendar,
  ClipboardList,
  Cpu,
  FileText,
  Send,
  ShieldAlert,
  User,
} from 'lucide-react';
import {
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
import { ChatResponse, DigitalTwin } from '../types/api';
import { ReportWorkflowPanel } from '../components/ReportWorkflowPanel';
import { StatusBadge } from '../components/StatusBadge';

type TwinTab =
  | 'overview'
  | 'clinical'
  | 'reports'
  | 'treatment'
  | 'predictions'
  | 'monitoring'
  | 'chatbot';

export const DigitalTwinPage: React.FC<{ patientId: string }> = ({ patientId }) => {
  const [twin, setTwin] = React.useState<DigitalTwin | null>(null);
  const [tab, setTab] = React.useState<TwinTab>('overview');
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [busyAction, setBusyAction] = React.useState<string | null>(null);

  // Quick update fields
  const [stageEdit, setStageEdit] = React.useState('');
  const [newBiomarkerName, setNewBiomarkerName] = React.useState('');
  const [newBiomarkerValue, setNewBiomarkerValue] = React.useState('');

  // Patient chatbot state
  const [chatInput, setChatInput] = React.useState('');
  const [chatLog, setChatLog] = React.useState<ChatResponse[]>([]);

  const loadTwin = React.useCallback(async () => {
    if (!patientId) return;
    setLoading(true);
    try {
      const data = await api.getDigitalTwin(patientId);
      setTwin(data);
      setStageEdit(data.overview.stage || '');
      setError(null);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [patientId]);

  React.useEffect(() => {
    setChatLog([]);
    loadTwin();
  }, [loadTwin]);

  const handleUpdateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusyAction('updating');
    try {
      const payload: any = { stage: stageEdit };
      if (newBiomarkerName && newBiomarkerValue) {
        payload.new_biomarker = {
          name: newBiomarkerName,
          value: newBiomarkerValue,
          date: new Date().toISOString().slice(0, 10),
        };
      }
      const updated = await api.updateDigitalTwin(patientId, payload);
      setTwin(updated);
      setNewBiomarkerName('');
      setNewBiomarkerValue('');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunPredictions = async () => {
    setBusyAction('predict');
    try {
      await api.runSurvivalPrediction(patientId);
      await api.runRecurrencePrediction(patientId);
      await loadTwin();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  const handleDetectAnomalies = async () => {
    setBusyAction('anomaly');
    try {
      await api.detectPatientAnomalies(patientId);
      await loadTwin();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim()) return;
    setBusyAction('chat');
    try {
      const res = await api.sendChat({
        query: chatInput,
        patient_id: patientId,
        session_id: `twin-${patientId}`,
      });
      setChatLog((prev) => [...prev, res]);
      setChatInput('');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusyAction(null);
    }
  };

  if (loading && !twin) {
    return <div className="text-sm text-slate-500">Loading Digital Twin for {patientId}...</div>;
  }
  if (error && !twin) {
    return <div className="p-4 bg-rose-50 text-rose-700 rounded-xl">{error}</div>;
  }
  if (!twin) return null;

  const ov = twin.overview;
  const tabs: Array<{ id: TwinTab; label: string; icon: React.ComponentType<any> }> = [
    { id: 'overview', label: 'A. Overview', icon: User },
    { id: 'clinical', label: 'B. Clinical Profile', icon: ClipboardList },
    { id: 'reports', label: `C. Medical Reports (${twin.medical_reports.length})`, icon: FileText },
    { id: 'treatment', label: 'D. Treatment & Follow-up', icon: Calendar },
    { id: 'predictions', label: 'E. AI Predictions & SHAP', icon: BrainCircuit },
    { id: 'monitoring', label: `F. Monitoring (${twin.monitoring.reading_count})`, icon: Activity },
    { id: 'chatbot', label: 'G. Patient AI Chatbot', icon: Bot },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-slate-900 text-white rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-teal-400 text-xs font-semibold uppercase tracking-wider">
            <Cpu className="w-4 h-4" />
            Independent Patient Digital Twin
          </div>
          <h2 className="text-2xl font-bold">
            {ov.patient_id} — {ov.cancer_type} Cancer
          </h2>
          <p className="text-sm text-slate-300">
            {ov.age} yrs · {ov.sex} · Stage: {ov.stage || 'Not recorded'} · Site: {ov.site || 'Not recorded'}
          </p>
        </div>
        <div className="text-right space-y-1">
          <StatusBadge
            status={ov.is_synthetic ? 'pending' : 'approved'}
            label={ov.is_synthetic ? 'SYNTHETIC DEMO RECORD' : 'CUSTOM RECORD'}
          />
          <div className="text-xs text-slate-400">
            Last consolidated: {twin.last_updated.slice(0, 19)} UTC
          </div>
        </div>
      </div>

      <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
        <ShieldAlert className="w-4 h-4 shrink-0 text-amber-700" />
        <span>{twin.synthetic_notice}</span>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Sub-navigation tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {tabs.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                tab === t.id
                  ? 'bg-teal-600 text-white'
                  : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* A. Overview */}
      {tab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Demographics & Oncology Summary</h3>
            <dl className="grid grid-cols-2 gap-y-3 text-sm">
              <dt className="text-slate-500">Patient ID</dt>
              <dd className="font-mono font-semibold">{ov.patient_id}</dd>
              <dt className="text-slate-500">Age / Sex</dt>
              <dd>{ov.age} / {ov.sex}</dd>
              <dt className="text-slate-500">Cancer Category</dt>
              <dd>{ov.cancer_type}</dd>
              <dt className="text-slate-500">Diagnosis Date</dt>
              <dd>{ov.diagnosis_date}</dd>
              <dt className="text-slate-500">Cancer Stage</dt>
              <dd>{ov.stage || 'Not recorded'}</dd>
              <dt className="text-slate-500">Tumour Site</dt>
              <dd>{ov.site || 'Not recorded'}</dd>
              <dt className="text-slate-500">Histology</dt>
              <dd>{ov.histology || 'Not recorded'}</dd>
            </dl>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Medical History & Consolidated Counts</h3>
            <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
              {(ov.medical_history || []).map((h: string, i: number) => (
                <li key={i}>{h}</li>
              ))}
            </ul>
            <div className="pt-3 border-t border-slate-100 grid grid-cols-3 gap-3 text-center">
              <div className="p-3 bg-slate-50 rounded-lg">
                <div className="text-lg font-bold">{twin.clinical_profile.biomarkers.length}</div>
                <div className="text-xs text-slate-500">Biomarkers</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <div className="text-lg font-bold">{twin.medical_reports.length}</div>
                <div className="text-xs text-slate-500">Linked Reports</div>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <div className="text-lg font-bold">{twin.monitoring.anomaly_alerts.length}</div>
                <div className="text-xs text-slate-500">Anomaly Alerts</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* B. Clinical Profile */}
      {tab === 'clinical' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
              <h3 className="text-sm font-semibold text-slate-900">Symptoms & History</h3>
              <div>
                <div className="text-xs font-semibold text-slate-500 uppercase mb-1">Reported Symptoms</div>
                <div className="flex flex-wrap gap-2">
                  {twin.clinical_profile.symptoms.map((s, idx) => (
                    <span key={idx} className="px-2.5 py-1 rounded-md bg-slate-100 text-xs text-slate-800">
                      {s}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-500 uppercase mb-1">Biomarkers</div>
                <div className="space-y-2">
                  {twin.clinical_profile.biomarkers.map((b) => (
                    <div key={b.biomarker_id} className="flex justify-between p-2.5 rounded-lg bg-slate-50 text-sm">
                      <span className="font-semibold text-slate-800">{b.name}</span>
                      <span className="text-slate-700">{b.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
              <h3 className="text-sm font-semibold text-slate-900">Laboratory Results & Observations</h3>
              <div className="space-y-2">
                {twin.clinical_profile.observations_and_labs.map((o) => (
                  <div key={o.observation_id} className="p-3 rounded-lg border border-slate-200 text-sm">
                    <div className="flex justify-between font-medium">
                      <span>{o.observation_type}</span>
                      <span>
                        {o.value} {o.unit || ''}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 mt-1">
                      Date: {o.observation_date || 'N/A'} · {o.reference_range || 'No reference interval'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Update Twin Form */}
          <form
            onSubmit={handleUpdateProfile}
            className="bg-white border border-slate-200 rounded-xl p-5 flex flex-wrap items-end gap-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Update Stage Field</label>
              <input
                value={stageEdit}
                onChange={(e) => setStageEdit(e.target.value)}
                className="text-sm border border-slate-300 rounded-lg px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Add Biomarker Name</label>
              <input
                value={newBiomarkerName}
                onChange={(e) => setNewBiomarkerName(e.target.value)}
                placeholder="e.g. BRCA1"
                className="text-sm border border-slate-300 rounded-lg px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Biomarker Value</label>
              <input
                value={newBiomarkerValue}
                onChange={(e) => setNewBiomarkerValue(e.target.value)}
                placeholder="e.g. Negative"
                className="text-sm border border-slate-300 rounded-lg px-3 py-2"
              />
            </div>
            <button
              type="submit"
              disabled={busyAction !== null}
              className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700"
            >
              {busyAction === 'updating' ? 'Saving...' : 'Update Digital Twin'}
            </button>
          </form>
        </div>
      )}

      {/* C. Medical Reports */}
      {tab === 'reports' && (
        <ReportWorkflowPanel
          patientId={patientId}
          reports={twin.medical_reports as any}
          onRefresh={loadTwin}
        />
      )}

      {/* D. Treatment & Follow-up */}
      {tab === 'treatment' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
            <h3 className="text-sm font-semibold text-slate-900">Clinical Timeline</h3>
            <div className="space-y-3 border-l-2 border-teal-500 pl-4">
              {twin.treatment_and_followup.clinical_timeline.map((ev, idx) => (
                <div key={idx} className="text-sm">
                  <div className="text-xs font-semibold text-teal-700">
                    {ev.date} · {ev.category.toUpperCase()}
                  </div>
                  <div className="font-medium text-slate-900">{ev.title}</div>
                  <div className="text-xs text-slate-600">{ev.detail}</div>
                </div>
              ))}
            </div>
          </div>
          <div className="space-y-4">
            <div className="bg-white border border-slate-200 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Treatment & Consultation History</h3>
              <ul className="space-y-2 text-sm">
                {twin.treatment_and_followup.treatments.map((t) => (
                  <li key={t.treatment_id} className="p-2.5 bg-slate-50 rounded-lg">
                    <div className="text-xs font-semibold text-slate-500">{t.event_date}</div>
                    <div>{t.description}</div>
                  </li>
                ))}
              </ul>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-slate-900 mb-2">Follow-Up Records</h3>
              <ul className="space-y-2 text-sm">
                {twin.treatment_and_followup.followups.map((f) => (
                  <li key={f.followup_id} className="p-2.5 bg-slate-50 rounded-lg">
                    <div className="text-xs font-semibold text-slate-500">{f.followup_date}</div>
                    <div>{f.description}</div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* E. Predictions & SHAP */}
      {tab === 'predictions' && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleRunPredictions}
              disabled={busyAction !== null}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
            >
              {busyAction === 'predict' ? 'Running Inference...' : 'Evaluate DeepSurv & XGBoost'}
            </button>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">DeepSurv Survival Prediction</h3>
                <StatusBadge status={twin.predictions.survival.status || 'NOT_RUN'} />
              </div>
              <pre className="text-xs bg-slate-50 p-3 rounded-lg overflow-x-auto">
                {JSON.stringify(twin.predictions.survival, null, 2)}
              </pre>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">XGBoost Recurrence Prediction</h3>
                <StatusBadge status={twin.predictions.recurrence.status || 'NOT_RUN'} />
              </div>
              <pre className="text-xs bg-slate-50 p-3 rounded-lg overflow-x-auto">
                {JSON.stringify(twin.predictions.recurrence, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}

      {/* F. Wearable Monitoring */}
      {tab === 'monitoring' && (
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="text-xs font-semibold px-2.5 py-1 rounded bg-amber-100 text-amber-900">
                {twin.monitoring.data_source_label}
              </span>
              <span className="text-xs text-slate-600 ml-3">
                Avg HR: {twin.monitoring.summary.avg_heart_rate_bpm ?? 'N/A'} bpm · Avg SpO2:{' '}
                {twin.monitoring.summary.avg_spo2_percent ?? 'N/A'}% · Avg Steps:{' '}
                {twin.monitoring.summary.avg_steps ?? 'N/A'}
              </span>
            </div>
            <button
              type="button"
              onClick={handleDetectAnomalies}
              disabled={busyAction !== null}
              className="px-3.5 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-medium hover:bg-rose-700"
            >
              {busyAction === 'anomaly' ? 'Scoring...' : 'Run Isolation Forest Anomaly Detection'}
            </button>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={twin.monitoring.readings}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="timestamp" tickFormatter={(v) => String(v).slice(5, 10)} tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="heart_rate" name="Heart Rate (bpm)" stroke="#e11d48" />
                <Line type="monotone" dataKey="spo2" name="SpO2 (%)" stroke="#0284c7" />
                <Line type="monotone" dataKey="activity_minutes" name="Activity (min)" stroke="#0d9488" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-2">
              Patient Anomaly Alerts ({twin.monitoring.anomaly_alerts.length})
            </h3>
            {twin.monitoring.anomaly_alerts.length === 0 ? (
              <p className="text-sm text-slate-500">
                No anomalies flagged yet. Click "Run Isolation Forest Anomaly Detection" to evaluate readings.
              </p>
            ) : (
              <div className="space-y-2">
                {twin.monitoring.anomaly_alerts.map((al) => (
                  <div key={al.alert_id} className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm flex justify-between">
                    <div>
                      <div className="font-semibold text-rose-900">{al.reason}</div>
                      <div className="text-xs text-rose-700">
                        {al.timestamp} · Score: {al.anomaly_score} · Model: {al.model_version}
                      </div>
                    </div>
                    <StatusBadge status={al.severity} />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* G. Patient-specific Chatbot */}
      {tab === 'chatbot' && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="text-xs text-slate-600">
            Strictly scoped to <strong>{patientId}</strong> and general evidence from <code>Cancer_KB.pdf</code>. Never mixes other patients' records.
          </div>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {chatLog.map((msg, idx) => (
              <div key={idx} className="space-y-2 border border-slate-200 rounded-xl p-4 bg-slate-50">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-900">Q: {msg.query}</span>
                  <StatusBadge status="processed" label={`Route: ${msg.query_route}`} />
                </div>
                <pre className="whitespace-pre-wrap text-sm text-slate-800 font-sans">
                  {msg.generated_answer}
                </pre>
                <div className="text-xs text-slate-500">
                  Sources ({msg.retrieved_sources.length}):{' '}
                  {msg.retrieved_sources.map((s) => s.label).join(' | ')}
                </div>
              </div>
            ))}
          </div>
          <form onSubmit={handleSendChat} className="flex gap-2">
            <input
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder={`Ask about ${patientId}'s biomarkers, reports, monitoring, or cancer concepts...`}
              className="flex-1 text-sm border border-slate-300 rounded-lg px-3 py-2"
            />
            <button
              type="submit"
              disabled={busyAction === 'chat'}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700"
            >
              <Send className="w-4 h-4" />
              Ask Twin AI
            </button>
          </form>
        </div>
      )}
    </div>
  );
};
