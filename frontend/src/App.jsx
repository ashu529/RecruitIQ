import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import AppShell from './components/layout/AppShell'
import CandidateDetailPage from './pages/CandidateDetailPage'
import JobWorkspacePage from './pages/JobWorkspacePage'
import JobsDashboardPage from './pages/JobsDashboardPage'

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<JobsDashboardPage />} />
          <Route path="/jobs/:jobId" element={<JobWorkspacePage />} />
          <Route path="/candidates/:candidateId" element={<CandidateDetailPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  )
}
