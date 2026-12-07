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
import { NavPageId, PatientSummary } from './types/api';

export function App() {
  const [activePage, setActivePage] = React.useState<NavPageId>('dashboard');
  const [patients, setPatients] = React.useState<PatientSummary[]>([]);
  const [selectedPatientId, setSelectedPatientId] = React.useState<string>('SYN-BR-001');
  const [globalSearch, setGlobalSearch] = React.useState<string>('');

  const loadPatients = React.useCallback(async () => {
    try {
      const list = await api.listPatients();
      setPatients(list);
      if (list.length > 0 && !list.some((p) => p.patient_id === selectedPatientId)) {
        setSelectedPatientId(list[0].patient_id);
      }
    } catch {
      // Errors handled individually inside pages
    }
  }, [selectedPatientId]);

  React.useEffect(() => {
    loadPatients();
  }, [loadPatients]);

  const handleOpenTwin = (patientId: string) => {
    setSelectedPatientId(patientId);
    setActivePage('digital-twins');
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      patients={patients}
      selectedPatientId={selectedPatientId}
      onSelectPatient={setSelectedPatientId}
      globalSearch={globalSearch}
      onGlobalSearchChange={setGlobalSearch}
    >
      {activePage === 'dashboard' && (
        <DashboardPage onNavigate={setActivePage} onSelectPatient={setSelectedPatientId} />
      )}
      {activePage === 'patients' && (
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
        />
      )}
      {activePage === 'anomalies' && <AnomalyAlertsPage onOpenTwin={handleOpenTwin} />}
      {activePage === 'chatbot' && (
        <ChatbotPage patients={patients} selectedPatientId={selectedPatientId} />
      )}
      {activePage === 'settings' && <SettingsPage />}
    </Layout>
  );
}

export default App;
