import { clsx } from 'clsx'
import type { AlertLevel } from '../types/api'

interface StatusBadgeProps {
  level: AlertLevel
  pulse?: boolean
  size?: 'sm' | 'md'
}

const CONFIG: Record<AlertLevel, { label: string; classes: string; dot: string }> = {
  normal:   { label: 'Normal',   classes: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30', dot: 'bg-emerald-400' },
  warning:  { label: 'Warning',  classes: 'bg-amber-500/10  text-amber-400  border-amber-500/30',  dot: 'bg-amber-400'  },
  critical: { label: 'Critical', classes: 'bg-red-500/10    text-red-400    border-red-500/30',    dot: 'bg-red-400'    },
}

export function StatusBadge({ level, pulse = false, size = 'md' }: StatusBadgeProps) {
  const cfg = CONFIG[level]
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 rounded-full border font-medium',
        size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs',
        cfg.classes
      )}
    >
      <span
        className={clsx(
          'rounded-full',
          size === 'sm' ? 'h-1.5 w-1.5' : 'h-2 w-2',
          cfg.dot,
          pulse && level !== 'normal' && 'animate-pulse'
        )}
      />
      {cfg.label}
    </span>
  )
}
