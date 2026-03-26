// useTimeSeries — fetches time series data for a specific sensor
import { useCallback, useEffect, useState } from 'react'
import { ariaApi } from '../services/api'
import type { SensorTimeSeries } from '../types/api'

interface UseTimeSeriesReturn {
  data: SensorTimeSeries | null
  loading: boolean
  error: string | null
  refetch: () => void
}

export function useTimeSeries(
  chillerId: string,
  sensorName: string,
  hours = 6
): UseTimeSeriesReturn {
  const [data, setData] = useState<SensorTimeSeries | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchData = useCallback(async () => {
    if (!chillerId || !sensorName) return
    setLoading(true)
    try {
      const result = await ariaApi.getSensorTimeSeries(chillerId, sensorName, hours)
      setData(result)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch time series')
    } finally {
      setLoading(false)
    }
  }, [chillerId, sensorName, hours])

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 10000) // refresh every 10s
    return () => clearInterval(interval)
  }, [fetchData])

  return { data, loading, error, refetch: fetchData }
}
