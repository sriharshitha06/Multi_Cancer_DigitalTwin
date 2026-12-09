import React from 'react';
import { Layout } from './components/Layout';
import { AnomalyAlertsPage } from './pages/AnomalyAlertsPage';
import { CancerManagementPage } from './pages/CancerManagementPage';
import { ChatbotPage } from './pages/ChatbotPage';
import { DashboardPage } from './pages/DashboardPage';
import { DigitalTwinPage } from './pages/DigitalTwinPage';
import { ExplainabilityPage } from './pages/ExplainabilityPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { MedicalReportsPage } from './pages/MedicalReportsPage';
import { PatientsPage } from './pages/PatientsPage';
import { PredictionsPage } from './pages/PredictionsPage';
import { SettingsPage } from './pages/SettingsPage';
import { WearableMonitoringPage } from './pages/WearableMonitoringPage';
import { api } from './services/api';
import { AuthSession, NavPageId, PatientSummary } from './types/api';
import { PatientAccountsPage } from './pages/PatientAccountsPage';

export function App() {
  const [session, setSession] = React.useState<AuthSession | null>(null);
  const [checkingSession, setCheckingSession] = React.useState(true);
  const [loginBusy, setLoginBusy] = React.useState(false);
  const [loginError, setLoginError] = React.useState<string | null>(null);
  const [activePage, setActivePage] = React.useState<NavPageId>('dashboard');
  const [patients, setPatients] = React.useState<PatientSummary[]>([]);
  const [selectedPatientId, setSelectedPatientId] = React.useState<string>('SYN-BR-001');
  const [globalSearch, setGlobalSearch] = React.useState<string>('');

  React.useEffect(() => {
    const token = localStorage.getItem('multi-cancer-access-token');
    if (!token) {
      setCheckingSession(false);
      return;
    }
    api.getSession()
      .then((current) => {
        if (current.role === 'patient') setSelectedPatientId(current.patient_id || '');
        setSession({ ...current, access_token: token } as AuthSession);
      })
      .catch(() => localStorage.removeItem('multi-cancer-access-token'))
      .finally(() => setCheckingSession(false));
  }, []);

  const handleLogin = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setLoginBusy(true);
    setLoginError(null);
    try {
      const result = await api.login(String(form.get('username') || ''), String(form.get('password') || ''));
      localStorage.setItem('multi-cancer-access-token', result.access_token);
      if (result.role === 'patient') setSelectedPatientId(result.patient_id || '');
      setSession(result);
      setActivePage('dashboard');
    } catch (err: any) {
      setLoginError(err.message || 'Unable to sign in.');
    } finally {
      setLoginBusy(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('multi-cancer-access-token');
    setSession(null);
    setPatients([]);
    setSelectedPatientId('');
    setActivePage('dashboard');
  };

  const handleNavigate = (page: NavPageId) => {
    const patientPages: NavPageId[] = ['dashboard', 'digital-twins', 'reports', 'monitoring', 'chatbot', 'settings'];
    if (session?.role === 'patient' && !patientPages.includes(page)) return;
    setActivePage(page);
  };

  const loadPatients = React.useCallback(async () => {
    if (!session) return;
    try {
      const list = await api.listPatients();
      setPatients(list);
      if (session.role === 'patient') {
        setSelectedPatientId(session.patient_id || '');
      } else if (list.length > 0 && !list.some((p) => p.patient_id === selectedPatientId)) {
        setSelectedPatientId(list[0].patient_id);
      }
    } catch {
      // Errors handled individually inside pages
    }
  }, [session, selectedPatientId]);

  React.useEffect(() => {
    loadPatients();
  }, [loadPatients]);

  const handleOpenTwin = (patientId: string) => {
    if (session?.role === 'patient' && patientId !== session.patient_id) return;
    setSelectedPatientId(patientId);
    setActivePage('digital-twins');
  };

  if (checkingSession) return <div className="min-h-screen grid place-items-center bg-slate-50 text-sm text-slate-600">Checking your session…</div>;
  if (!session) return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <form onSubmit={handleLogin} className="w-full max-w-md bg-white border border-slate-200 rounded-2xl shadow-sm p-8 space-y-5">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-teal-700">Multi-Cancer Digital Twin</div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">Sign in</h1>
          <p className="mt-2 text-sm text-slate-600">Patients use their patient ID. Hospital staff use the shared admin login.</p>
        </div>
        {loginError && <div role="alert" className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">{loginError}</div>}
        <label className="block text-sm font-medium text-slate-700">Username
          <input name="username" required autoComplete="username" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" placeholder="Patient ID or staff username" />
        </label>
        <label className="block text-sm font-medium text-slate-700">Password
          <input name="password" required type="password" autoComplete="current-password" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <button disabled={loginBusy} className="w-full rounded-lg bg-teal-700 px-4 py-2.5 font-medium text-white hover:bg-teal-800 disabled:opacity-60">
          {loginBusy ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  );

  return (
    <Layout
      activePage={activePage}
      onNavigate={handleNavigate}
      patients={patients}
      selectedPatientId={selectedPatientId}
      onSelectPatient={setSelectedPatientId}
      globalSearch={globalSearch}
      onGlobalSearchChange={setGlobalSearch}
      session={session}
      onLogout={handleLogout}
    >
      {activePage === 'dashboard' && (
        <DashboardPage onNavigate={handleNavigate} onSelectPatient={setSelectedPatientId} isAdmin={session.role === 'admin'} />
      )}
      {activePage === 'patients' && session.role === 'admin' && (
        <PatientsPage
          initialSearch={globalSearch}
          onOpenTwin={handleOpenTwin}
          onPatientsChanged={loadPatients}
        />
      )}
      {activePage === 'digital-twins' && <DigitalTwinPage patientId={selectedPatientId} />}
      {activePage === 'reports' && (
        <MedicalReportsPage
          patients={patients}
          selectedPatientId={selectedPatientId}
          onSelectPatient={setSelectedPatientId}
          isAdmin={session.role === 'admin'}
        />
      )}
      {activePage === 'knowledge' && <KnowledgeBasePage />}
      {activePage === 'cancer-management' && <CancerManagementPage onOpenTwin={handleOpenTwin} />}
      {activePage === 'predictions' && (
        <PredictionsPage
          patients={patients}
          selectedPatientId={selectedPatientId}
          onSelectPatient={setSelectedPatientId}
        />
      )}
      {activePage === 'explainability' && (
        <ExplainabilityPage
          patients={patients}
          selectedPatientId={selectedPatientId}
          onSelectPatient={setSelectedPatientId}
        />
      )}
      {activePage === 'monitoring' && (
        <WearableMonitoringPage
          patients={patients}
          selectedPatientId={selectedPatientId}
          onSelectPatient={setSelectedPatientId}
          isAdmin={session.role === 'admin'}
        />
      )}
      {activePage === 'anomalies' && <AnomalyAlertsPage onOpenTwin={handleOpenTwin} />}
      {activePage === 'chatbot' && (
        <ChatbotPage patients={patients} selectedPatientId={selectedPatientId} />
      )}
      {activePage === 'settings' && <SettingsPage />}
      {activePage === 'accounts' && session.role === 'admin' && <PatientAccountsPage />}
    </Layout>
  );
}

export default App;
