import { Activity, AlertTriangle, CheckCircle, Thermometer, Zap } from 'lucide-react'
import { clsx } from 'clsx'
import { formatDistanceToNow } from 'date-fns'
import type { ChillerStatus } from '../types/api'
import { StatusBadge } from './StatusBadge'
import { AnomalyScoreGauge } from './AnomalyScoreGauge'

interface ChillerCardProps {
  chiller: ChillerStatus
  selected?: boolean
  onClick?: () => void
}

const FAULT_LABELS: Record<string, string> = {
  refrigerant_leak:  'Refrigerant Leak',
  condenser_fouling: 'Condenser Fouling',
  bearing_wear:      'Bearing Wear',
  unknown:           'Unknown Fault',
}

export function ChillerCard({ chiller, selected, onClick }: ChillerCardProps) {
  const lastSeen = chiller.last_reading_at
    ? formatDistanceToNow(new Date(chiller.last_reading_at), { addSuffix: true })
    : 'Never'

  const anomalyRate =
    chiller.readings_last_hour > 0
      ? ((chiller.anomalies_last_hour / chiller.readings_last_hour) * 100).toFixed(1)
      : '0.0'

  return (
    <div
      onClick={onClick}
      className={clsx(
        'cursor-pointer rounded-xl border p-4 transition-all duration-200',
        'hover:border-slate-500 hover:bg-slate-800/50',
        selected
          ? 'border-sky-500/50 bg-sky-500/5 ring-1 ring-sky-500/30'
          : chiller.alert_level === 'critical'
          ? 'border-red-500/30 bg-red-500/5'
          : chiller.alert_level === 'warning'
          ? 'border-amber-500/30 bg-amber-500/5'
          : 'border-aria-border bg-aria-panel'
      )}
    >
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2">
            <span
              className={clsx(
                'h-2 w-2 rounded-full',
                chiller.is_online ? 'bg-emerald-400' : 'bg-slate-500',
                chiller.is_online && 'animate-pulse'
              )}
            />
            <span className="text-sm font-semibold text-white">{chiller.chiller_id}</span>
          </div>
          <p className="mt-0.5 text-xs text-slate-400 truncate max-w-[160px]">
            {chiller.chiller_name}
          </p>
        </div>
        <StatusBadge level={chiller.alert_level} pulse size="sm" />
      </div>

      {/* Gauge + Metrics */}
      <div className="mt-4 flex items-center justify-between">
        <AnomalyScoreGauge score={chiller.current_anomaly_score ?? 0} size="sm" />
        <div className="space-y-2 text-right">
          <div className="flex items-center justify-end gap-1.5">
            <Activity className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-xs text-slate-300">
              {chiller.readings_last_hour} readings/h
            </span>
          </div>
          <div className="flex items-center justify-end gap-1.5">
            <AlertTriangle className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-xs text-slate-300">{anomalyRate}% anomaly rate</span>
          </div>
          <div className="flex items-center justify-end gap-1.5">
            <Zap className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-xs text-slate-400">{lastSeen}</span>
          </div>
        </div>
      </div>

      {/* Active fault */}
      {chiller.is_anomaly && chiller.active_fault_type && (
        <div className="mt-3 flex items-center gap-2 rounded-lg bg-red-500/10 px-3 py-2 border border-red-500/20">
          <AlertTriangle className="h-3.5 w-3.5 text-red-400 flex-shrink-0" />
          <span className="text-xs font-medium text-red-300">
            {FAULT_LABELS[chiller.active_fault_type] ?? chiller.active_fault_type}
          </span>
        </div>
      )}
    </div>
  )
}
