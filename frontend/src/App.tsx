/**
 * ARIA — App Router
 * =================
 * React Router v6 setup with all V1–V4 routes.
 * Default route renders the latest dashboard (DashboardV3 with V4 copilot tab).
 */

import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { DashboardV3 } from './pages/DashboardV3'
import { OpsCommandCenter, EventDetail, ExecutiveDashboard } from './pages/copilot'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Default: V3 unified dashboard */}
        <Route path="/" element={<DashboardV3 />} />

        {/* V4 Ops Copilot routes */}
        <Route path="/copilot" element={<OpsCommandCenter />} />
        <Route path="/copilot/events/:eventId" element={<EventDetail />} />
        <Route path="/copilot/executive" element={<ExecutiveDashboard />} />

        {/* Catch-all fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
