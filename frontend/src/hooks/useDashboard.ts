// useDashboard — polling hook for real-time dashboard data
import { useCallback, useEffect, useRef, useState } from 'react'
import { ariaApi } from '../services/api'
import type { DashboardSummary, HealthResponse } from '../types/api'

const POLL_INTERVAL_MS = 5000 // 5 seconds

interface UseDashboardReturn {
  dashboard: DashboardSummary | null
  health: HealthResponse | null
  loading: boolean
  error: string | null
  lastUpdated: Date | null
  refresh: () => void
}

export function useDashboard(): UseDashboardReturn {
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null)
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const fetchData = useCallback(async () => {
    try {
      const [dashboardData, healthData] = await Promise.all([
        ariaApi.getDashboard(),
        ariaApi.health(),
      ])
      setDashboard(dashboardData)
      setHealth(healthData)
      setLastUpdated(new Date())
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchData()
    intervalRef.current = setInterval(fetchData, POLL_INTERVAL_MS)
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [fetchData])

  return { dashboard, health, loading, error, lastUpdated, refresh: fetchData }
}
