import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { format } from 'date-fns'
import type { SensorTimeSeries, TimeSeriesPoint } from '../types/api'

interface SensorChartProps {
  data: SensorTimeSeries
  height?: number
  showAnomalyThreshold?: boolean
  thresholdValue?: number
}

interface ChartPoint {
  time: string
  value: number
  is_anomaly: boolean
  rawTime: Date
}

function formatDataPoint(point: TimeSeriesPoint): ChartPoint {
  const date = new Date(point.timestamp)
  return {
    time: format(date, 'HH:mm'),
    value: Number(point.value.toFixed(3)),
    is_anomaly: point.is_anomaly,
    rawTime: date,
  }
}

// Custom dot to highlight anomalous points
function AnomalyDot(props: {
  cx?: number
  cy?: number
  payload?: ChartPoint
}) {
  const { cx, cy, payload } = props
  if (!payload?.is_anomaly || cx === undefined || cy === undefined) return null
  return (
    <circle
      cx={cx}
      cy={cy}
      r={4}
      fill="#ef4444"
      stroke="#fff"
      strokeWidth={1.5}
    />
  )
}

const SENSOR_COLORS: Record<string, string> = {
  suction_pressure:       '#0ea5e9',
  discharge_pressure:     '#f59e0b',
  oil_pressure:           '#8b5cf6',
  suction_temp:           '#06b6d4',
  discharge_temp:         '#f97316',
  cooling_water_in_temp:  '#22d3ee',
  cooling_water_out_temp: '#fb923c',
  compressor_current:     '#a78bfa',
  anomaly_score:          '#ef4444',
}

export function SensorChart({
  data,
  height = 200,
  showAnomalyThreshold = false,
  thresholdValue,
}: SensorChartProps) {
  const chartData = data.data.map(formatDataPoint)
  const color = SENSOR_COLORS[data.sensor_name] ?? '#64748b'

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <span className="text-sm font-medium text-slate-300">
          {data.sensor_name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
        </span>
        <span className="text-xs text-slate-500">{data.unit}</span>
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={`grad-${data.sensor_name}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%"  stopColor={color} stopOpacity={0.25} />
              <stop offset="95%" stopColor={color} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis
            dataKey="time"
            tick={{ fill: '#64748b', fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fill: '#64748b', fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            width={40}
          />
          <Tooltip
            contentStyle={{
              background: '#1e293b',
              border: '1px solid #334155',
              borderRadius: 8,
              fontSize: 12,
              color: '#e2e8f0',
            }}
            formatter={(value: number) => [`${value} ${data.unit}`, data.sensor_name]}
            labelFormatter={(label) => `Time: ${label}`}
          />
          {showAnomalyThreshold && thresholdValue !== undefined && (
            <ReferenceLine
              y={thresholdValue}
              stroke="#ef4444"
              strokeDasharray="4 4"
              strokeWidth={1}
              label={{ value: 'Threshold', fill: '#ef4444', fontSize: 10 }}
            />
          )}
          <Area
            type="monotone"
            dataKey="value"
            stroke={color}
            strokeWidth={1.5}
            fill={`url(#grad-${data.sensor_name})`}
            dot={<AnomalyDot />}
            activeDot={{ r: 5, fill: color }}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
