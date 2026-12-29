import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { RefreshProvider } from './hooks/refresh';
import { SelectionProvider } from './hooks/selection';
import { SessionProvider } from './hooks/session';
import { ToastProvider } from './hooks/toast';
import { PointerLight } from './components/common/Motion';
import { AppLayout } from './components/layout/AppLayout';
import { FrontPage } from './pages/FrontPage';
import { OverviewPage } from './pages/OverviewPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { IncidentsPage } from './pages/IncidentsPage';
import { InvestigationPage } from './pages/InvestigationPage';
import { DiagnosisPage } from './pages/DiagnosisPage';
import { IntegrityPage } from './pages/IntegrityPage';
import { AuditPage } from './pages/AuditPage';
import { SettingsPage } from './pages/SettingsPage';
import { CasesPage } from './pages/CasesPage';
import { CasePage } from './pages/CasePage';
import { ServicesPage } from './pages/ServicesPage';
import { ReportsPage } from './pages/ReportsPage';
import { EvidencePage, HypothesesPage, RobustnessPage, TimelinePage } from './pages/CaseLenses';
import { NotFoundPage } from './pages/NotFoundPage';

export default function App() {
  return (
    <BrowserRouter>
      <RefreshProvider>
        <SessionProvider>
        <ToastProvider>
        <SelectionProvider>
          <PointerLight />
          <Routes>
            <Route index element={<FrontPage />} />
            <Route element={<AppLayout />}>
              <Route path="overview" element={<OverviewPage />} />
              <Route path="cases" element={<CasesPage />} />
              <Route path="cases/:caseId" element={<CasePage />} />
              <Route path="evidence/:caseId?" element={<EvidencePage />} />
              <Route path="hypotheses/:caseId?" element={<HypothesesPage />} />
              <Route path="timeline/:caseId?" element={<TimelinePage />} />
              <Route path="robustness/:caseId?" element={<RobustnessPage />} />
              <Route path="monitoring" element={<MonitoringPage />} />
              <Route path="services" element={<ServicesPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="incidents" element={<IncidentsPage />} />
              <Route path="investigation/:incidentId?" element={<InvestigationPage />} />
              <Route path="diagnosis/:incidentId?" element={<DiagnosisPage />} />
              <Route path="integrity/:incidentId?" element={<IntegrityPage />} />
              <Route path="audit" element={<AuditPage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </SelectionProvider>
        </ToastProvider>
        </SessionProvider>
      </RefreshProvider>
    </BrowserRouter>
  );
}
