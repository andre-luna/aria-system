// ARIA API Client
// Typed wrapper around the ARIA FastAPI backend

import type {
  DashboardSummary,
  HealthResponse,
  SensorReading,
  SensorTimeSeries,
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
}
