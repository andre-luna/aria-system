import React, { useState, useEffect, useCallback } from 'react'
import { Activity, Cpu, Thermometer, Zap, RefreshCw, Settings } from 'lucide-react'
import { MetricCard }        from '../components/MetricCard'
import { ChillerCard }       from '../components/ChillerCard'
import { SensorChart }       from '../components/SensorChart'
import { AnomalyScoreGauge } from '../components/AnomalyScoreGauge'
import { ForecastChart }     from '../components/ForecastChart'
import { DriftMonitor }      from '../components/DriftMonitor'
import { MLOpsPanel }        from '../components/MLOpsPanel'
import { apiClient }         from '../services/api'

const POLL_INTERVAL_MS = 10_000  // 10 seconds

export const DashboardV2: React.FC = () => {
  const [dashboardData, setDashboardData] = useState<any>(null)
  const [forecastData,  setForecastData]  = useState<Record<string, any>>({})
  const [driftReport,   setDriftReport]   = useState<any>(null)
  const [mlopsData,     setMlopsData]     = useState<any>(null)
  const [isLoading,     setIsLoading]     = useState(true)
  const [lastUpdated,   setLastUpdated]   = useState<Date | null>(null)
  const [activeChiller, setActiveChiller] = useState<string>('CHILLER-001')
  const [activeTab,     setActiveTab]     = useState<'overview' | 'forecast' | 'drift' | 'mlops'>('overview')

  const fetchDashboard = useCallback(async () => {
    try {
      const [summary, drift, mlops] = await Promise.allSettled([
        apiClient.getFleetSummary(),
        apiClient.getDriftReport(activeChiller),
        apiClient.getMLOpsStatus(),
      ])

      if (summary.status === 'fulfilled') setDashboardData(summary.value)
      if (drift.status   === 'fulfilled') setDriftReport(drift.value)
      if (mlops.status   === 'fulfilled') setMlopsData(mlops.value)

      setLastUpdated(new Date())
    } catch (err) {
      console.error('Dashboard fetch error:', err)
    } finally {
      setIsLoading(false)
    }
  }, [activeChiller])

  const fetchForecast = useCallback(async () => {
    try {
      const sensors = ['discharge_pressure', 'compressor_current', 'discharge_temp']
      const results = await Promise.allSettled(
        sensors.map(s => apiClient.getForecast(activeChiller, s, 24))
      )
      const newForecast: Record<string, any> = {}
      sensors.forEach((s, i) => {
        if (results[i].status === 'fulfilled') newForecast[s] = (results[i] as any).value
      })
      setForecastData(newForecast)
    } catch (err) {
      console.error('Forecast fetch error:', err)
    }
  }, [activeChiller])

  useEffect(() => {
    fetchDashboard()
    fetchForecast()
    const timer = setInterval(fetchDashboard, POLL_INTERVAL_MS)
    return () => clearInterval(timer)
  }, [fetchDashboard, fetchForecast])

  const chiller = dashboardData?.chillers?.find((c: any) => c.chiller_id === activeChiller)
  const chillers = dashboardData?.chillers ?? []

  const tabs = [
    { id: 'overview', label: 'Visão Geral',  icon: Activity },
    { id: 'forecast', label: 'Previsão',     icon: TrendingUp },
    { id: 'drift',    label: 'Drift',        icon: RefreshCw },
    { id: 'mlops',    label: 'MLOps',        icon: Settings },
  ] as const

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Top Bar */}
      <header className="border-b border-gray-800 bg-gray-900 px-6 py-3">
        <div className="flex items-center justify-between max-w-screen-2xl mx-auto">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Cpu size={16} />
            </div>
            <div>
              <h1 className="text-sm font-bold text-white">ARIA</h1>
              <p className="text-xs text-gray-400">Autonomous Reliability & Intelligence Analytics · V2</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            {lastUpdated && (
              <p className="text-xs text-gray-500">
                Atualizado: {lastUpdated.toLocaleTimeString('pt-BR')}
              </p>
            )}
            <div className="flex items-center gap-1.5">
              <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span className="text-xs text-emerald-400">Live</span>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-screen-2xl mx-auto px-6 py-6">
        {/* Fleet Overview — top KPIs */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <MetricCard
            title="Chillers Ativos"
            value={chillers.length}
            icon={<Cpu size={16} />}
            color="blue"
          />
          <MetricCard
            title="Anomalias (24h)"
            value={chillers.reduce((a: number, c: any) => a + (c.anomaly_count ?? 0), 0)}
            icon={<Activity size={16} />}
            color={chillers.some((c: any) => c.max_alert_level === 'critical') ? 'red' : 'yellow'}
          />
          <MetricCard
            title="Drift Detectado"
            value={driftReport?.drift_detected ? 'Sim' : 'Não'}
            icon={<RefreshCw size={16} />}
            color={driftReport?.drift_detected ? 'yellow' : 'green'}
          />
          <MetricCard
            title="Modelos Ativos"
            value={mlopsData?.active_models ?? '—'}
            icon={<Settings size={16} />}
            color="purple"
          />
        </div>

        {/* Chiller Selector */}
        <div className="flex gap-3 mb-6 overflow-x-auto pb-1">
          {chillers.map((c: any) => (
            <ChillerCard
              key={c.chiller_id}
              chiller={c}
              isSelected={c.chiller_id === activeChiller}
              onClick={() => setActiveChiller(c.chiller_id)}
            />
          ))}
        </div>

        {/* Tab Navigation */}
        <div className="flex gap-1 mb-6 bg-gray-900 rounded-xl p-1 w-fit">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id as any)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                activeTab === id
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-400 hover:text-white hover:bg-gray-800'
              }`}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        {activeTab === 'overview' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-4">
              <SensorChart
                chillerId={activeChiller}
                sensorName="discharge_pressure"
                label="Pressão de Descarga"
                unit=" bar"
              />
              <SensorChart
                chillerId={activeChiller}
                sensorName="compressor_current"
                label="Corrente do Compressor"
                unit=" A"
              />
            </div>
            <div className="space-y-4">
              <AnomalyScoreGauge
                chillerId={activeChiller}
                score={chiller?.avg_anomaly_score ?? 0}
                alertLevel={chiller?.max_alert_level ?? 'normal'}
              />
              <DriftMonitor report={driftReport} />
            </div>
          </div>
        )}

        {activeTab === 'forecast' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
            {Object.entries(forecastData).map(([sensor, data]: [string, any]) => (
              <ForecastChart
                key={sensor}
                sensorName={sensor}
                forecast={data?.forecast ?? []}
                ttf={data?.ttf ?? null}
                unit={sensor.includes('pressure') ? ' bar' : sensor.includes('temp') ? ' °C' : ' A'}
              />
            ))}
            {Object.keys(forecastData).length === 0 && (
              <div className="col-span-3 text-center py-12 text-gray-500">
                <TrendingUp size={32} className="mx-auto mb-3 opacity-30" />
                <p>Treine os modelos de forecasting para ver previsões aqui.</p>
                <p className="text-xs mt-1 font-mono">
                  python ml/training/train_forecaster.py --data-path data/processed/training_data.csv
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'drift' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <DriftMonitor report={driftReport} className="lg:col-span-2" />
          </div>
        )}

        {activeTab === 'mlops' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <MLOpsPanel
              models={mlopsData?.models ?? []}
              lastRetrainAt={mlopsData?.last_retrain_at}
              nextScheduledRetrain={mlopsData?.next_scheduled_retrain}
              driftTriggered={driftReport?.drift_detected}
            />
          </div>
        )}
      </div>
    </div>
  )
}

// Needed for the TrendingUp icon used in the forecast tab
function TrendingUp({ size, className }: { size: number; className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <polyline points="23 6 13.5 15.5 8.5 10.5 1 18" />
      <polyline points="17 6 23 6 23 12" />
    </svg>
  )
}

export default DashboardV2
