import React from 'react';
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bot,
  BrainCircuit,
  Cpu,
  FileText,
  FolderKanban,
  LayoutDashboard,
  KeyRound,
  Menu,
  Search,
  Settings,
  ShieldAlert,
  Sparkles,
  Users,
  X,
  LogOut,
} from 'lucide-react';
import { AuthSession, NavPageId, PatientSummary } from '../types/api';

interface LayoutProps {
  activePage: NavPageId;
  onNavigate: (page: NavPageId) => void;
  patients: PatientSummary[];
  selectedPatientId: string;
  onSelectPatient: (patientId: string) => void;
  globalSearch: string;
  onGlobalSearchChange: (value: string) => void;
  session: AuthSession;
  onLogout: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ id: NavPageId; label: string; icon: React.ComponentType<any> }> = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'patients', label: 'Patients', icon: Users },
  { id: 'accounts', label: 'Patient Logins', icon: KeyRound },
  { id: 'digital-twins', label: 'Digital Twins', icon: Cpu },
  { id: 'reports', label: 'Medical Reports', icon: FileText },
  { id: 'knowledge', label: 'Cancer Knowledge Base', icon: BookOpen },
  { id: 'cancer-management', label: 'Cancer Management', icon: FolderKanban },
  { id: 'predictions', label: 'AI Predictions', icon: BrainCircuit },
  { id: 'explainability', label: 'Explainable AI', icon: Sparkles },
  { id: 'monitoring', label: 'Wearable Monitoring', icon: Activity },
  { id: 'anomalies', label: 'Anomaly Alerts', icon: AlertTriangle },
  { id: 'chatbot', label: 'AI Chatbot', icon: Bot },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onNavigate,
  patients,
  selectedPatientId,
  onSelectPatient,
  globalSearch,
  onGlobalSearchChange,
  session,
  onLogout,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = React.useState(false);

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Mobile Sidebar Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-68 bg-slate-900 text-slate-100 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-teal-400">
              Research Prototype
            </div>
            <h1 className="text-sm font-bold leading-snug text-white mt-0.5">
              Multi-Cancer Digital Twin
            </h1>
          </div>
          <button
            type="button"
            className="lg:hidden p-1 text-slate-400 hover:text-white"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.filter((item) => session.role === 'admin' || ['dashboard', 'digital-twins', 'reports', 'monitoring', 'chatbot', 'settings'].includes(item.id)).map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id);
                  setMobileOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors text-left ${
                  isActive
                    ? 'bg-teal-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400 space-y-1">
          <div className="font-semibold text-amber-300 flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
            <span>Synthetic Data Mode</span>
          </div>
          <p className="leading-relaxed">
            Preloaded records are fictional demonstration data. Not for clinical diagnosis or treatment.
          </p>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden p-2 rounded-md border border-slate-200 text-slate-600 hover:bg-slate-100"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              {session.role === 'admin' && <input
                type="text"
                value={globalSearch}
                onChange={(e) => onGlobalSearchChange(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') onNavigate('patients');
                }}
                placeholder="Search Patient ID (e.g. SYN-BR-001)..."
                className="pl-9 pr-3 py-1.5 w-60 sm:w-72 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500"
              />}
            </div>
          </div>

          <div className="flex items-center gap-3">
            {session.role === 'admin' ? <><label className="text-xs font-medium text-slate-500 hidden sm:inline">
              Active Twin:
            </label><select
              value={selectedPatientId}
              onChange={(e) => onSelectPatient(e.target.value)}
              className="text-sm border border-slate-300 rounded-lg px-3 py-1.5 bg-white font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
            >
              {patients.map((p) => (
                <option key={p.patient_id} value={p.patient_id}>
                  {p.patient_id} — {p.cancer_type} ({p.age}{p.sex[0]})
                </option>
              ))}
            </select><button
              type="button"
              onClick={() => onNavigate('digital-twins')}
              className="px-3 py-1.5 rounded-lg bg-teal-600 text-white text-sm font-medium hover:bg-teal-700 transition-colors"
            >
              Open Twin
            </button></> : <span className="text-sm font-medium text-slate-700">My patient record: {session.patient_id}</span>}
            <span className="text-xs rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-600">{session.role === 'admin' ? 'Hospital admin' : 'Patient'}</span>
            <button type="button" onClick={onLogout} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50">
              <LogOut className="w-4 h-4" /> Sign out
            </button>
          </div>
        </header>

        {/* Research Disclaimer Strip */}
        <div className="bg-amber-50 border-b border-amber-200 px-4 lg:px-6 py-2 text-xs text-amber-900 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-700 shrink-0" />
          <span>
            <strong>Healthcare Research & Decision-Support Prototype:</strong> Supplied patient profiles, reports, biomarkers, and wearable streams are synthetic demonstration data (`SIMULATED_NOT_DEVICE_MEASURED`). Not clinically validated.
          </span>
        </div>

        {/* Page Content */}
        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
