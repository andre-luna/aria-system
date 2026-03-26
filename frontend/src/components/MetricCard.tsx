import { clsx } from 'clsx'
import type { ReactNode } from 'react'

interface MetricCardProps {
  title: string
  value: string | number
  subtitle?: string
  icon?: ReactNode
  trend?: 'up' | 'down' | 'neutral'
  highlight?: 'normal' | 'warning' | 'critical'
}

const HIGHLIGHT_CLASSES = {
  normal:   'border-emerald-500/20 bg-emerald-500/5',
  warning:  'border-amber-500/20  bg-amber-500/5',
  critical: 'border-red-500/20    bg-red-500/5',
}

export function MetricCard({ title, value, subtitle, icon, trend, highlight }: MetricCardProps) {
  return (
    <div
      className={clsx(
        'rounded-xl border bg-aria-panel p-5 transition-all duration-300',
        highlight ? HIGHLIGHT_CLASSES[highlight] : 'border-aria-border'
      )}
    >
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-white">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {icon && (
          <div className="rounded-lg bg-slate-700/50 p-2.5 text-slate-300">
            {icon}
          </div>
        )}
      </div>
    </div>
  )
}
