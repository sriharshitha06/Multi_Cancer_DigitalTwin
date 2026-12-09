import React from 'react';
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Cpu,
  FileCheck2,
  FileText,
  Users,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { NavPageId } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

export const DashboardPage: React.FC<{
  onNavigate: (page: NavPageId) => void;
  onSelectPatient: (pid: string) => void;
  isAdmin: boolean;
}> = ({ onNavigate, onSelectPatient, isAdmin }) => {
  const [summary, setSummary] = React.useState<any>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    api
      .getDashboardSummary()
      .then(setSummary)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading dashboard metrics...</div>;
  if (error) return <div className="p-4 bg-rose-50 text-rose-700 rounded-xl">{error}</div>;

  const m = summary.metrics;
  const statCards = [
    { label: 'Total Patients', value: m.total_patients, icon: Users, page: 'patients' as NavPageId },
    { label: 'Digital Twins Active', value: m.digital_twins_active, icon: Cpu, page: 'digital-twins' as NavPageId },
    { label: 'Reports Uploaded', value: m.reports_uploaded, icon: FileText, page: 'reports' as NavPageId },
    { label: 'Reports Processed', value: m.reports_processed, icon: FileCheck2, page: 'reports' as NavPageId },
    { label: 'Monitoring Records', value: m.monitoring_records, icon: Activity, page: 'monitoring' as NavPageId },
    { label: 'Anomaly Alerts', value: m.anomaly_alerts, icon: AlertTriangle, page: 'anomalies' as NavPageId },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">{isAdmin ? 'Research Dashboard' : 'My Health Dashboard'}</h2>
          <p className="text-sm text-slate-600 mt-0.5">
            {isAdmin ? 'Consolidated multi-cancer Digital Twin overview, report ingestion, monitoring, and model status.' : 'A private overview of your patient record, reports, and monitoring activity.'}
          </p>
        </div>
        {isAdmin && <button
          type="button"
          onClick={() => onNavigate('patients')}
          className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800"
        >
          View All Patients
        </button>}
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.label}
              type="button"
              onClick={() => onNavigate(card.page)}
              className="text-left bg-white border border-slate-200 rounded-xl p-4 hover:border-teal-400 transition-colors"
            >
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-medium">{card.label}</span>
                <Icon className="w-4 h-4 text-teal-600" />
              </div>
              <div className="text-2xl font-bold text-slate-900 mt-2">{card.value}</div>
            </button>
          );
        })}
      </div>

      {/* Charts & Status */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-4">
            Cancer Category Distribution
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.cancer_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="cancer_type" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0d9488" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">AI & Knowledge Readiness</h3>
          <div className="space-y-3 text-sm">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <div>
                <div className="font-medium text-slate-800">DeepSurv Survival Model</div>
                <div className="text-xs text-slate-500">PyTorch CoxPH architecture</div>
              </div>
              <StatusBadge status={summary.models_status.deepsurv.status} />
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <div>
                <div className="font-medium text-slate-800">XGBoost Recurrence Model</div>
                <div className="text-xs text-slate-500">Clinical recurrence classifier</div>
              </div>
              <StatusBadge status={summary.models_status.xgboost_recurrence.status} />
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-indigo-600" />
                <div>
                  <div className="font-medium text-slate-800">Cancer_KB.pdf Vector Index</div>
                  <div className="text-xs text-slate-500">
                    {summary.knowledge_status.vector_store_ready
                      ? `${summary.knowledge_status.document_record?.total_chunks ?? 0} chunks indexed`
                      : 'Ready to ingest on Knowledge page'}
                  </div>
                </div>
              </div>
              <StatusBadge
                status={summary.knowledge_status.vector_store_ready ? 'ingested' : 'pending'}
                label={summary.knowledge_status.vector_store_ready ? 'Indexed' : 'Not Indexed'}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Recent Platform Activity</h3>
        {summary.recent_activity.length === 0 ? (
          <p className="text-sm text-slate-500">No activity recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {summary.recent_activity.map((act: any, idx: number) => (
              <div key={idx} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-sm">
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      if (act.patient_id && act.patient_id !== 'General') {
                        onSelectPatient(act.patient_id);
                        onNavigate('digital-twins');
                      }
                    }}
                    className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-800 hover:bg-teal-50"
                  >
                    {act.patient_id}
                  </button>
                  <span className="text-slate-700">{act.title}</span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={act.status} />
                  <span className="text-xs text-slate-400">{act.timestamp.slice(0, 19)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
