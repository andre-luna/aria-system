import React from 'react'
import { AlertTriangle, CheckCircle, XCircle, Activity } from 'lucide-react'

interface FeatureDrift {
  drift_detected: boolean
  drift_score: number
  p_value: number
  stattest: string
  ref_mean?: number
  cur_mean?: number
  mean_shift_pct?: number
}

interface DriftReport {
  chiller_id: string | null
  drift_detected: boolean
  drift_score: number
  drifted_features: string[]
  per_feature: Record<string, FeatureDrift>
  alert_level: 'normal' | 'warning' | 'critical'
  computed_at: string
  method: string
  reference_rows?: number
  current_rows?: number
}

interface DriftMonitorProps {
  report: DriftReport | null
  isLoading?: boolean
  className?: string
}

const SENSOR_LABELS: Record<string, string> = {
  suction_pressure:       'P. Sucção',
  discharge_pressure:     'P. Descarga',
  oil_pressure:           'P. Óleo',
  suction_temp:           'T. Sucção',
  discharge_temp:         'T. Descarga',
  cooling_water_in_temp:  'T. Água Entrada',
  cooling_water_out_temp: 'T. Água Saída',
  compressor_current:     'Corrente',
}

const ALERT_CONFIG = {
  normal: {
    icon:  CheckCircle,
    color: 'text-emerald-400',
    bg:    'bg-emerald-400/10 border-emerald-400/30',
    label: 'Distribuição Estável',
  },
  warning: {
    icon:  AlertTriangle,
    color: 'text-yellow-400',
    bg:    'bg-yellow-400/10 border-yellow-400/30',
    label: 'Drift Moderado Detectado',
  },
  critical: {
    icon:  XCircle,
    color: 'text-red-400',
    bg:    'bg-red-400/10 border-red-400/30',
    label: 'Drift Crítico — Retreinamento Recomendado',
  },
}

const DriftBar: React.FC<{ score: number; drifted: boolean }> = ({ score, drifted }) => {
  const width = Math.min(score * 100, 100)
  const color = drifted ? 'bg-red-500' : 'bg-emerald-500'
  return (
    <div className="w-full bg-gray-700 rounded-full h-1.5 mt-1">
      <div
        className={`${color} h-1.5 rounded-full transition-all duration-500`}
        style={{ width: `${width}%` }}
      />
    </div>
  )
}

export const DriftMonitor: React.FC<DriftMonitorProps> = ({
  report,
  isLoading = false,
  className = '',
}) => {
  if (isLoading) {
    return (
      <div className={`bg-gray-800 rounded-xl border border-gray-700 p-4 animate-pulse ${className}`}>
        <div className="h-4 bg-gray-700 rounded w-1/3 mb-3" />
        <div className="h-20 bg-gray-700 rounded" />
      </div>
    )
  }

  if (!report) {
    return (
      <div className={`bg-gray-800 rounded-xl border border-gray-700 p-4 ${className}`}>
        <div className="flex items-center gap-2 text-gray-500">
          <Activity size={16} />
          <span className="text-sm">Aguardando dados de drift...</span>
        </div>
      </div>
    )
  }

  const alertCfg = ALERT_CONFIG[report.alert_level]
  const AlertIcon = alertCfg.icon
  const driftPct = Math.round(report.drift_score * 100)

  return (
    <div className={`bg-gray-800 rounded-xl border border-gray-700 p-4 ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-white">Monitoramento de Drift</h3>
        <span className="text-xs text-gray-500">
          Método: {report.method === 'evidently' ? 'Evidently AI' : 'KS Test + PSI'}
        </span>
      </div>

      {/* Alert Banner */}
      <div className={`flex items-center gap-3 rounded-lg border p-3 mb-4 ${alertCfg.bg}`}>
        <AlertIcon size={18} className={alertCfg.color} />
        <div className="flex-1">
          <p className={`text-sm font-semibold ${alertCfg.color}`}>{alertCfg.label}</p>
          <p className="text-xs text-gray-400 mt-0.5">
            {driftPct}% das features com drift
            {report.drifted_features.length > 0 && (
              <> · {report.drifted_features.map(f => SENSOR_LABELS[f] ?? f).join(', ')}</>
            )}
          </p>
        </div>
        <div className="text-right">
          <p className={`text-2xl font-bold font-mono ${alertCfg.color}`}>{driftPct}%</p>
        </div>
      </div>

      {/* Per-Feature Breakdown */}
      {Object.keys(report.per_feature).length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-medium text-gray-400 uppercase tracking-wide mb-2">
            Detalhamento por Feature
          </p>
          {Object.entries(report.per_feature).map(([feature, stats]) => (
            <div key={feature} className="flex items-center gap-3">
              <div className="w-28 flex-shrink-0">
                <p className="text-xs text-gray-300 truncate">
                  {SENSOR_LABELS[feature] ?? feature}
                </p>
              </div>
              <div className="flex-1">
                <DriftBar score={stats.drift_score} drifted={stats.drift_detected} />
              </div>
              <div className="w-16 text-right flex-shrink-0">
                <span className={`text-xs font-mono ${stats.drift_detected ? 'text-red-400' : 'text-emerald-400'}`}>
                  {(stats.drift_score * 100).toFixed(1)}%
                </span>
              </div>
              <div className="w-12 text-right flex-shrink-0">
                {stats.drift_detected ? (
                  <span className="text-xs text-red-400 font-medium">DRIFT</span>
                ) : (
                  <span className="text-xs text-emerald-400">OK</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between mt-4 pt-3 border-t border-gray-700">
        <p className="text-xs text-gray-500">
          Ref: {report.reference_rows?.toLocaleString() ?? '—'} amostras ·
          Atual: {report.current_rows?.toLocaleString() ?? '—'} amostras
        </p>
        <p className="text-xs text-gray-500">
          {new Date(report.computed_at).toLocaleTimeString('pt-BR')}
        </p>
      </div>
    </div>
  )
}

export default DriftMonitor
