import { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CheckCircle,
  Clock,
  Database,
  RefreshCw,
  Server,
  Thermometer,
  Wifi,
  WifiOff,
  Zap,
} from 'lucide-react'
import { format } from 'date-fns'
import { useDashboard } from '../hooks/useDashboard'
import { useTimeSeries } from '../hooks/useTimeSeries'
import { ChillerCard } from '../components/ChillerCard'
import { MetricCard } from '../components/MetricCard'
import { SensorChart } from '../components/SensorChart'
import { StatusBadge } from '../components/StatusBadge'
import { clsx } from 'clsx'

const SENSOR_OPTIONS = [
  { key: 'anomaly_score',          label: 'Anomaly Score' },
  { key: 'suction_pressure',       label: 'Suction Pressure' },
  { key: 'discharge_pressure',     label: 'Discharge Pressure' },
  { key: 'discharge_temp',         label: 'Discharge Temp' },
  { key: 'compressor_current',     label: 'Motor Current' },
  { key: 'oil_pressure',           label: 'Oil Pressure' },
  { key: 'cooling_water_out_temp', label: 'CW Outlet Temp' },
]

export function Dashboard() {
  const { dashboard, health, loading, error, lastUpdated, refresh } = useDashboard()
  const [selectedChiller, setSelectedChiller] = useState<string>('CHILLER-001')
  const [selectedSensor, setSelectedSensor] = useState<string>('anomaly_score')
  const [timeWindow, setTimeWindow] = useState<number>(6)

  const { data: timeSeriesData, loading: tsLoading } = useTimeSeries(
    selectedChiller,
    selectedSensor,
    timeWindow
  )

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-aria-dark">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-2 border-sky-500 border-t-transparent" />
          <p className="mt-4 text-sm text-slate-400">Connecting to ARIA...</p>
        </div>
      </div>
    )
  }

  if (error && !dashboard) {
    return (
      <div className="flex h-screen items-center justify-center bg-aria-dark">
        <div className="max-w-md rounded-xl border border-red-500/30 bg-red-500/10 p-6 text-center">
          <WifiOff className="mx-auto h-10 w-10 text-red-400" />
          <h2 className="mt-3 text-lg font-semibold text-white">Cannot connect to ARIA API</h2>
          <p className="mt-2 text-sm text-slate-400">{error}</p>
          <p className="mt-1 text-xs text-slate-500">Make sure the backend is running: docker-compose up</p>
          <button
            onClick={refresh}
            className="mt-4 rounded-lg bg-red-500/20 px-4 py-2 text-sm text-red-300 hover:bg-red-500/30 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  const activeAnomalies = dashboard?.active_anomalies ?? 0
  const overallAlertLevel =
    activeAnomalies === 0 ? 'normal' : activeAnomalies <= 1 ? 'warning' : 'critical'

  return (
    <div className="min-h-screen bg-aria-dark text-white">
      {/* ── Top Navigation Bar ── */}
      <header className="sticky top-0 z-10 border-b border-aria-border bg-aria-dark/95 backdrop-blur">
        <div className="mx-auto flex max-w-screen-2xl items-center justify-between px-6 py-3">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/20 border border-sky-500/30">
              <Activity className="h-4 w-4 text-sky-400" />
            </div>
            <div>
              <span className="text-sm font-bold text-white tracking-wide">ARIA</span>
              <span className="ml-2 text-xs text-slate-500">Industrial Intelligence Platform</span>
            </div>
          </div>

          {/* Status Bar */}
          <div className="flex items-center gap-4">
            {/* API Health */}
            <div className="flex items-center gap-1.5">
              {health?.database_connected ? (
                <Database className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Database className="h-3.5 w-3.5 text-red-400" />
              )}
              <span className="text-xs text-slate-400">DB</span>
            </div>
            <div className="flex items-center gap-1.5">
              {health?.model_loaded ? (
                <Server className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Server className="h-3.5 w-3.5 text-amber-400" />
              )}
              <span className="text-xs text-slate-400">
                {health?.model_loaded ? 'Model Ready' : 'Model Offline'}
              </span>
            </div>

            {/* Overall status */}
            <StatusBadge level={overallAlertLevel} pulse />

            {/* Last updated */}
            {lastUpdated && (
              <div className="flex items-center gap-1 text-xs text-slate-500">
                <Clock className="h-3 w-3" />
                {format(lastUpdated, 'HH:mm:ss')}
              </div>
            )}

            {/* Refresh */}
            <button
              onClick={refresh}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors"
              title="Refresh"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-screen-2xl px-6 py-6">
        {/* ── Summary Metrics ── */}
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 mb-6">
          <MetricCard
            title="Total Chillers"
            value={dashboard?.total_chillers ?? 0}
            subtitle={`${dashboard?.online_chillers ?? 0} online`}
            icon={<Server className="h-4 w-4" />}
          />
          <MetricCard
            title="Active Anomalies"
            value={dashboard?.active_anomalies ?? 0}
            subtitle="Requires attention"
            icon={<AlertTriangle className="h-4 w-4" />}
            highlight={activeAnomalies > 0 ? (activeAnomalies > 1 ? 'critical' : 'warning') : 'normal'}
          />
          <MetricCard
            title="Anomaly Rate"
            value={`${((dashboard?.anomaly_rate_last_hour ?? 0) * 100).toFixed(1)}%`}
            subtitle="Last 60 minutes"
            icon={<Activity className="h-4 w-4" />}
          />
          <MetricCard
            title="Readings Today"
            value={(dashboard?.total_readings_today ?? 0).toLocaleString()}
            subtitle="Across all chillers"
            icon={<Zap className="h-4 w-4" />}
          />
        </div>

        {/* ── Main Content: Chiller List + Detail Panel ── */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[320px_1fr]">
          {/* Chiller List */}
          <div>
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Monitored Chillers
            </h2>
            <div className="space-y-3">
              {dashboard?.chillers.map((chiller) => (
                <ChillerCard
                  key={chiller.chiller_id}
                  chiller={chiller}
                  selected={selectedChiller === chiller.chiller_id}
                  onClick={() => setSelectedChiller(chiller.chiller_id)}
                />
              ))}
              {(!dashboard || dashboard.chillers.length === 0) && (
                <div className="rounded-xl border border-aria-border bg-aria-panel p-6 text-center">
                  <p className="text-sm text-slate-400">No chillers registered.</p>
                  <p className="mt-1 text-xs text-slate-500">
                    Start the simulator: python data/simulator/chiller_simulator.py --mode stream
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Detail Panel */}
          <div className="space-y-5">
            {/* Sensor Selector */}
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                {selectedChiller} — Sensor Detail
              </h2>
              <div className="flex flex-wrap gap-2 ml-auto">
                {SENSOR_OPTIONS.map((opt) => (
                  <button
                    key={opt.key}
                    onClick={() => setSelectedSensor(opt.key)}
                    className={clsx(
                      'rounded-lg px-3 py-1 text-xs font-medium transition-colors',
                      selectedSensor === opt.key
                        ? 'bg-sky-500/20 text-sky-300 border border-sky-500/30'
                        : 'bg-slate-700/50 text-slate-400 border border-transparent hover:border-slate-600'
                    )}
                  >
                    {opt.label}
                  </button>
                ))}
                {/* Time window */}
                <select
                  value={timeWindow}
                  onChange={(e) => setTimeWindow(Number(e.target.value))}
                  className="rounded-lg bg-slate-700/50 px-3 py-1 text-xs text-slate-300 border border-transparent hover:border-slate-600 outline-none"
                >
                  <option value={1}>1h</option>
                  <option value={6}>6h</option>
                  <option value={24}>24h</option>
                </select>
              </div>
            </div>

            {/* Chart Panel */}
            <div className="rounded-xl border border-aria-border bg-aria-panel p-5">
              {tsLoading ? (
                <div className="flex h-48 items-center justify-center">
                  <div className="h-6 w-6 animate-spin rounded-full border-2 border-sky-500 border-t-transparent" />
                </div>
              ) : timeSeriesData && timeSeriesData.data.length > 0 ? (
                <SensorChart
                  data={timeSeriesData}
                  height={220}
                  showAnomalyThreshold={selectedSensor === 'anomaly_score'}
                  thresholdValue={selectedSensor === 'anomaly_score' ? 0.5 : undefined}
                />
              ) : (
                <div className="flex h-48 items-center justify-center">
                  <div className="text-center">
                    <Activity className="mx-auto h-8 w-8 text-slate-600" />
                    <p className="mt-2 text-sm text-slate-500">No data for this time window.</p>
                    <p className="text-xs text-slate-600">Start the simulator to generate data.</p>
                  </div>
                </div>
              )}
            </div>

            {/* All sensors grid */}
            <div>
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                All Sensors — Last 1h
              </h3>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {['suction_pressure', 'discharge_pressure', 'discharge_temp', 'compressor_current'].map(
                  (sensor) => (
                    <AllSensorMiniChart
                      key={sensor}
                      chillerId={selectedChiller}
                      sensorName={sensor}
                    />
                  )
                )}
              </div>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="mt-8 border-t border-aria-border px-6 py-4">
        <div className="mx-auto flex max-w-screen-2xl items-center justify-between">
          <span className="text-xs text-slate-600">
            ARIA v1.0 — NH₃ Refrigeration Intelligence Platform
          </span>
          <span className="text-xs text-slate-600">
            Model: IsolationForest v1 · Refresh: 5s
          </span>
        </div>
      </footer>
    </div>
  )
}

// Mini chart for the all-sensors grid
function AllSensorMiniChart({
  chillerId,
  sensorName,
}: {
  chillerId: string
  sensorName: string
}) {
  const { data, loading } = useTimeSeries(chillerId, sensorName, 1)

  return (
    <div className="rounded-xl border border-aria-border bg-aria-panel p-4">
      {loading ? (
        <div className="flex h-24 items-center justify-center">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-sky-500 border-t-transparent" />
        </div>
      ) : data && data.data.length > 0 ? (
        <SensorChart data={data} height={100} />
      ) : (
        <div className="flex h-24 items-center justify-center">
          <p className="text-xs text-slate-600">No data</p>
        </div>
      )}
    </div>
  )
}
