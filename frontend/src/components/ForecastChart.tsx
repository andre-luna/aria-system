import React, { useMemo } from 'react'
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
} from 'recharts'
import { format, parseISO } from 'date-fns'

interface ForecastPoint {
  ds: string
  yhat: number
  yhat_lower: number
  yhat_upper: number
}

interface TTFEstimate {
  ttf_hours: number | null
  threshold_value: number | null
  threshold_level: string
  unit: string
  breach_time: string | null
  confidence: 'high' | 'medium' | 'low'
  status: 'safe' | 'at_risk' | 'monitor'
}

interface ForecastChartProps {
  sensorName: string
  forecast: ForecastPoint[]
  ttf: TTFEstimate | null
  unit?: string
  className?: string
}

const SENSOR_LABELS: Record<string, string> = {
  discharge_pressure:     'Pressão de Descarga',
  suction_pressure:       'Pressão de Sucção',
  discharge_temp:         'Temperatura de Descarga',
  compressor_current:     'Corrente do Compressor',
  cooling_water_out_temp: 'Temperatura Água de Saída',
}

const TTF_STATUS_COLORS = {
  safe:     'text-emerald-400',
  monitor:  'text-yellow-400',
  at_risk:  'text-red-400',
}

const CONFIDENCE_LABELS = {
  high:   '▲ Alta',
  medium: '◆ Média',
  low:    '▼ Baixa',
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-gray-900 border border-gray-700 rounded-lg p-3 text-xs shadow-xl">
      <p className="text-gray-400 mb-1">{label}</p>
      {payload.map((entry: any) => (
        <p key={entry.name} style={{ color: entry.color }} className="font-mono">
          {entry.name}: {typeof entry.value === 'number' ? entry.value.toFixed(2) : entry.value}
        </p>
      ))}
    </div>
  )
}

export const ForecastChart: React.FC<ForecastChartProps> = ({
  sensorName,
  forecast,
  ttf,
  unit = '',
  className = '',
}) => {
  const chartData = useMemo(() => {
    return forecast.map((point) => ({
      time:        format(parseISO(point.ds), 'HH:mm'),
      yhat:        point.yhat,
      yhat_lower:  point.yhat_lower,
      yhat_upper:  point.yhat_upper,
      // Recharts Area needs [lower, upper] for band rendering
      band:        [point.yhat_lower, point.yhat_upper] as [number, number],
    }))
  }, [forecast])

  const label = SENSOR_LABELS[sensorName] ?? sensorName

  return (
    <div className={`bg-gray-800 rounded-xl border border-gray-700 p-4 ${className}`}>
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-sm font-semibold text-white">{label}</h3>
          <p className="text-xs text-gray-400 mt-0.5">Previsão — próximas 24h</p>
        </div>

        {/* TTF Badge */}
        {ttf && ttf.ttf_hours !== null && (
          <div className={`text-right ${TTF_STATUS_COLORS[ttf.status]}`}>
            <p className="text-xs font-medium uppercase tracking-wide">TTF Estimado</p>
            <p className="text-lg font-bold font-mono">
              {ttf.ttf_hours.toFixed(1)}h
            </p>
            <p className="text-xs text-gray-400">
              Confiança: {CONFIDENCE_LABELS[ttf.confidence]}
            </p>
          </div>
        )}

        {ttf && ttf.ttf_hours === null && (
          <div className="text-right text-emerald-400">
            <p className="text-xs font-medium uppercase tracking-wide">Status</p>
            <p className="text-sm font-bold">Operação Normal</p>
          </div>
        )}
      </div>

      {/* Chart */}
      <ResponsiveContainer width="100%" height={200}>
        <ComposedChart data={chartData} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
          <XAxis
            dataKey="time"
            tick={{ fill: '#9CA3AF', fontSize: 10 }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fill: '#9CA3AF', fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => `${v.toFixed(1)}${unit}`}
            width={55}
          />
          <Tooltip content={<CustomTooltip />} />

          {/* Confidence band */}
          <Area
            type="monotone"
            dataKey="band"
            fill="#3B82F6"
            fillOpacity={0.15}
            stroke="none"
            legendType="none"
          />

          {/* Forecast line */}
          <Line
            type="monotone"
            dataKey="yhat"
            stroke="#3B82F6"
            strokeWidth={2}
            dot={false}
            name="Previsão"
          />

          {/* Threshold reference line */}
          {ttf?.threshold_value !== null && ttf?.threshold_value !== undefined && (
            <ReferenceLine
              y={ttf.threshold_value}
              stroke="#F59E0B"
              strokeDasharray="6 3"
              strokeWidth={1.5}
              label={{
                value: `Limite: ${ttf.threshold_value}${ttf.unit}`,
                fill: '#F59E0B',
                fontSize: 10,
                position: 'insideTopRight',
              }}
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>

      {/* Footer */}
      <div className="flex items-center justify-between mt-3 pt-3 border-t border-gray-700">
        <p className="text-xs text-gray-500">Modelo: Prophet · Intervalo 95%</p>
        {ttf?.breach_time && (
          <p className="text-xs text-yellow-400">
            Breach estimado: {format(parseISO(ttf.breach_time), 'dd/MM HH:mm')}
          </p>
        )}
      </div>
    </div>
  )
}

export default ForecastChart
