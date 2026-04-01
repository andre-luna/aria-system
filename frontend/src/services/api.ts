// ARIA API Client
// Typed wrapper around the ARIA FastAPI backend

import type {
  DashboardSummary,
  HealthResponse,
  SensorReading,
  SensorTimeSeries,
  // V4 Copilot types
  EventQueueResponse,
  EventDetailResponse,
  AnalyzeEventRequest,
  AnalyzeEventResponse,
  PlaybookListResponse,
  PlaybookDetailResponse,
  PlaybookExecutionCreate,
  PlaybookExecutionResponse,
  FeedbackCreate,
  FeedbackResponse,
  FeedbackSummary,
  ExecutiveSummaryResponse,
  AuditLogResponse,
} from '../types/api'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const API_V1 = `${API_BASE}/api/v1`

async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!response.ok) {
    const error = await response.text()
    throw new Error(`API error ${response.status}: ${error}`)
  }
  return response.json() as Promise<T>
}

export const ariaApi = {
  // ─── Core ──────────────────────────────────────────────────────────────────
  health: (): Promise<HealthResponse> =>
    fetchJSON<HealthResponse>(`${API_BASE}/health`),

  getDashboard: (): Promise<DashboardSummary> =>
    fetchJSON<DashboardSummary>(`${API_V1}/dashboard`),

  getRecentReadings: (
    chillerId: string,
    limit = 100,
    hours = 1
  ): Promise<SensorReading[]> =>
    fetchJSON<SensorReading[]>(
      `${API_V1}/chillers/${chillerId}/readings?limit=${limit}&hours=${hours}`
    ),

  getSensorTimeSeries: (
    chillerId: string,
    sensorName: string,
    hours = 6
  ): Promise<SensorTimeSeries> =>
    fetchJSON<SensorTimeSeries>(
      `${API_V1}/chillers/${chillerId}/timeseries/${sensorName}?hours=${hours}`
    ),

  // ─── V4 Ops Copilot ────────────────────────────────────────────────────────
  copilot: {
    /** Trigger full Copilot analysis pipeline for an event */
    analyzeEvent: (req: AnalyzeEventRequest): Promise<AnalyzeEventResponse> =>
      fetchJSON<AnalyzeEventResponse>(`${API_V1}/copilot/events/analyze`, {
        method: 'POST',
        body: JSON.stringify(req),
      }),

    /** Get the prioritized open-event queue */
    getEventQueue: (params?: {
      status?: string
      severity?: string
      limit?: number
      offset?: number
    }): Promise<EventQueueResponse> => {
      const qs = new URLSearchParams(params as Record<string, string>).toString()
      return fetchJSON<EventQueueResponse>(
        `${API_V1}/copilot/events${qs ? `?${qs}` : ''}`
      )
    },

    /** Full event detail with recommendations */
    getEventDetail: (eventId: string): Promise<EventDetailResponse> =>
      fetchJSON<EventDetailResponse>(`${API_V1}/copilot/events/${eventId}`),

    /** Update event status */
    updateEventStatus: (
      eventId: string,
      status: string,
      resolution_notes?: string
    ): Promise<void> =>
      fetchJSON<void>(`${API_V1}/copilot/events/${eventId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status, resolution_notes }),
      }),

    /** Submit human feedback on a recommendation */
    submitFeedback: (
      recId: string,
      feedback: FeedbackCreate
    ): Promise<FeedbackResponse> =>
      fetchJSON<FeedbackResponse>(
        `${API_V1}/copilot/recommendations/${recId}/feedback`,
        { method: 'POST', body: JSON.stringify(feedback) }
      ),

    /** Get global feedback stats */
    getFeedbackStats: (): Promise<FeedbackSummary> =>
      fetchJSON<FeedbackSummary>(`${API_V1}/copilot/feedback/stats`),

    /** List available playbooks */
    getPlaybooks: (): Promise<PlaybookListResponse> =>
      fetchJSON<PlaybookListResponse>(`${API_V1}/copilot/playbooks`),

    /** Playbook detail with steps */
    getPlaybookDetail: (playbookId: string): Promise<PlaybookDetailResponse> =>
      fetchJSON<PlaybookDetailResponse>(
        `${API_V1}/copilot/playbooks/${playbookId}`
      ),

    /** Start a playbook execution */
    executePlaybook: (
      req: PlaybookExecutionCreate
    ): Promise<PlaybookExecutionResponse> =>
      fetchJSON<PlaybookExecutionResponse>(
        `${API_V1}/copilot/playbooks/execute`,
        { method: 'POST', body: JSON.stringify(req) }
      ),

    /** Executive summary */
    getExecutiveSummary: (
      period: 'shift' | 'day' | 'week'
    ): Promise<ExecutiveSummaryResponse> =>
      fetchJSON<ExecutiveSummaryResponse>(
        `${API_V1}/copilot/summary?period=${period}`
      ),

    /** System-wide audit log */
    getAuditLog: (limit = 50): Promise<AuditLogResponse> =>
      fetchJSON<AuditLogResponse>(
        `${API_V1}/copilot/audit?limit=${limit}`
      ),
  },
}
