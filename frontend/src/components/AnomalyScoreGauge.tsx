import { clsx } from 'clsx'

interface AnomalyScoreGaugeProps {
  score: number // 0.0 to 1.0
  size?: 'sm' | 'md' | 'lg'
}

function getColor(score: number): string {
  if (score < 0.5) return '#10b981' // emerald
  if (score < 0.75) return '#f59e0b' // amber
  return '#ef4444' // red
}

function getLabel(score: number): string {
  if (score < 0.5) return 'Normal'
  if (score < 0.75) return 'Warning'
  return 'Critical'
}

const SIZE_CONFIG = {
  sm:  { r: 28, stroke: 5, viewBox: 80,  fontSize: 'text-lg',  labelSize: 'text-xs' },
  md:  { r: 38, stroke: 7, viewBox: 100, fontSize: 'text-2xl', labelSize: 'text-xs' },
  lg:  { r: 52, stroke: 9, viewBox: 130, fontSize: 'text-3xl', labelSize: 'text-sm' },
}

export function AnomalyScoreGauge({ score, size = 'md' }: AnomalyScoreGaugeProps) {
  const cfg = SIZE_CONFIG[size]
  const center = cfg.viewBox / 2
  const circumference = 2 * Math.PI * cfg.r
  // Show only 270° of the circle (from 135° to 405°)
  const arcLength = circumference * 0.75
  const fillLength = arcLength * Math.min(score, 1.0)
  const color = getColor(score)
  const label = getLabel(score)

  return (
    <div className="flex flex-col items-center">
      <svg
        viewBox={`0 0 ${cfg.viewBox} ${cfg.viewBox}`}
        className={clsx(size === 'sm' ? 'h-20 w-20' : size === 'md' ? 'h-28 w-28' : 'h-36 w-36')}
      >
        {/* Background arc */}
        <circle
          cx={center}
          cy={center}
          r={cfg.r}
          fill="none"
          stroke="#1e293b"
          strokeWidth={cfg.stroke}
          strokeDasharray={`${arcLength} ${circumference}`}
          strokeDashoffset={0}
          strokeLinecap="round"
          transform={`rotate(135 ${center} ${center})`}
        />
        {/* Foreground arc */}
        <circle
          cx={center}
          cy={center}
          r={cfg.r}
          fill="none"
          stroke={color}
          strokeWidth={cfg.stroke}
          strokeDasharray={`${fillLength} ${circumference}`}
          strokeDashoffset={0}
          strokeLinecap="round"
          transform={`rotate(135 ${center} ${center})`}
          style={{ transition: 'stroke-dasharray 0.6s ease, stroke 0.4s ease' }}
        />
        {/* Score text */}
        <text
          x={center}
          y={center + 2}
          textAnchor="middle"
          dominantBaseline="middle"
          fill="white"
          className={clsx('font-bold', cfg.fontSize)}
          style={{ fontSize: size === 'sm' ? 14 : size === 'md' ? 20 : 26, fontWeight: 700 }}
        >
          {(score * 100).toFixed(0)}
        </text>
      </svg>
      <span
        className={clsx('mt-1 font-semibold', cfg.labelSize)}
        style={{ color }}
      >
        {label}
      </span>
    </div>
  )
}
