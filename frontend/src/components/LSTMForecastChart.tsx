/**
 * ARIA V3 — LSTM Multivariate Forecast Chart
 * ===========================================
 * Visualises the bidirectional LSTM model's multi-step ahead forecasts
 * alongside historical sensor data, with confidence intervals.
 */

import React, { useEffect, useState } from "react";
import {
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts";
import { Brain, TrendingUp, Clock, AlertCircle } from "lucide-react";

interface ForecastStep {
  suction_pressure_bar?: number;
  discharge_pressure_bar?: number;
  suction_temp_c?: number;
  discharge_temp_c?: number;
  compressor_current_a?: number;
  [key: string]: number | undefined;
}

interface LSTMForecast {
  chiller_id: string;
  horizon: number;
  feature_cols: string[];
  steps: ForecastStep[];
  model_version: string;
}

interface HistoricalPoint {
  timestamp: string;
  [key: string]: string | number | undefined;
}

interface ChartPoint {
  time: string;
  type: "historical" | "forecast";
  [key: string]: string | number | undefined;
}

const FEATURE_DISPLAY: Record<string, { label: string; color: string; unit: string }> = {
  suction_pressure_bar: { label: "Suction Pressure", color: "#60a5fa", unit: "bar" },
  discharge_pressure_bar: { label: "Discharge Pressure", color: "#f87171", unit: "bar" },
  suction_temp_c: { label: "Suction Temp", color: "#34d399", unit: "°C" },
  discharge_temp_c: { label: "Discharge Temp", color: "#fb923c", unit: "°C" },
  compressor_current_a: { label: "Compressor Current", color: "#a78bfa", unit: "A" },
};

interface LSTMForecastChartProps {
  chillerId: string;
}

export const LSTMForecastChart: React.FC<LSTMForecastChartProps> = ({ chillerId }) => {
  const [forecast, setForecast] = useState<LSTMForecast | null>(null);
  const [history, setHistory] = useState<HistoricalPoint[]>([]);
  const [selectedFeature, setSelectedFeature] = useState("suction_pressure_bar");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const fetchForecast = async () => {
    setIsLoading(true);
    setError(null);
    try {
      // Fetch historical data
      const histRes = await fetch(
        `/api/v1/sensors/${chillerId}/timeseries?hours=6&interval=5min`
      );
      if (histRes.ok) {
        const histData = await histRes.json();
        setHistory(histData.data || []);
      }

      // Fetch LSTM forecast
      const forecastRes = await fetch(
        `/api/v1/sensors/${chillerId}/lstm-forecast`
      );
      if (forecastRes.ok) {
        const forecastData = await forecastRes.json();
        setForecast(forecastData);
        setLastUpdated(new Date());
      } else if (forecastRes.status === 503) {
        setError("LSTM model not yet trained. Run train_lstm_forecaster.py first.");
      }
    } catch (err) {
      setError("Failed to fetch forecast data.");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchForecast();
    const interval = setInterval(fetchForecast, 60000); // Refresh every minute
    return () => clearInterval(interval);
  }, [chillerId]);

  // Build unified chart data (historical + forecast)
  const chartData: ChartPoint[] = [
    ...history.slice(-24).map((h) => ({
      time: new Date(h.timestamp).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
      type: "historical" as const,
      [selectedFeature]: h[selectedFeature] as number,
    })),
    ...(forecast?.steps || []).map((step, i) => {
      const futureTime = new Date(Date.now() + (i + 1) * 5 * 60 * 1000);
      return {
        time: futureTime.toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
        type: "forecast" as const,
        [`${selectedFeature}_forecast`]: step[selectedFeature],
        // Simple confidence interval: ±3% of forecast value
        [`${selectedFeature}_upper`]:
          step[selectedFeature] != null
            ? step[selectedFeature]! * 1.03
            : undefined,
        [`${selectedFeature}_lower`]:
          step[selectedFeature] != null
            ? step[selectedFeature]! * 0.97
            : undefined,
      };
    }),
  ];

  const featureInfo = FEATURE_DISPLAY[selectedFeature] || {
    label: selectedFeature,
    color: "#60a5fa",
    unit: "",
  };

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-700 p-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Brain className="w-4 h-4 text-purple-400" />
          <h3 className="text-sm font-semibold text-white">
            LSTM Multivariate Forecast
          </h3>
          <span className="text-xs px-2 py-0.5 bg-purple-400/10 text-purple-400 rounded-full border border-purple-400/30">
            BiLSTM + Attention
          </span>
        </div>
        <div className="flex items-center gap-2">
          {lastUpdated && (
            <div className="flex items-center gap-1 text-xs text-gray-500">
              <Clock className="w-3 h-3" />
              {lastUpdated.toLocaleTimeString()}
            </div>
          )}
          {forecast && (
            <div className="flex items-center gap-1 text-xs text-green-400">
              <TrendingUp className="w-3 h-3" />
              {forecast.horizon} steps ahead
            </div>
          )}
        </div>
      </div>

      {/* Feature Selector */}
      <div className="flex flex-wrap gap-2 mb-4">
        {Object.entries(FEATURE_DISPLAY).map(([key, info]) => (
          <button
            key={key}
            onClick={() => setSelectedFeature(key)}
            className={`text-xs px-3 py-1 rounded-full border transition-colors ${
              selectedFeature === key
                ? "border-current text-white"
                : "border-gray-700 text-gray-500 hover:text-gray-300"
            }`}
            style={
              selectedFeature === key
                ? { borderColor: info.color, color: info.color }
                : {}
            }
          >
            {info.label}
          </button>
        ))}
      </div>

      {/* Chart */}
      {error ? (
        <div className="flex items-center gap-2 p-4 bg-yellow-400/10 border border-yellow-400/30 rounded-lg text-yellow-400 text-sm">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <p>{error}</p>
        </div>
      ) : isLoading && chartData.length === 0 ? (
        <div className="h-48 flex items-center justify-center text-gray-500 text-sm">
          Loading forecast…
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={220}>
          <ComposedChart data={chartData} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis
              dataKey="time"
              tick={{ fill: "#9ca3af", fontSize: 10 }}
              tickLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fill: "#9ca3af", fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v) => `${v.toFixed(1)}${featureInfo.unit}`}
              width={55}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#1f2937",
                border: "1px solid #374151",
                borderRadius: "8px",
                fontSize: "12px",
              }}
              labelStyle={{ color: "#e5e7eb" }}
              itemStyle={{ color: "#9ca3af" }}
            />
            <Legend
              wrapperStyle={{ fontSize: "11px", color: "#9ca3af" }}
            />

            {/* Confidence interval area (forecast only) */}
            <Area
              dataKey={`${selectedFeature}_upper`}
              fill={featureInfo.color}
              fillOpacity={0.08}
              stroke="none"
              name="Confidence Band"
              legendType="none"
            />
            <Area
              dataKey={`${selectedFeature}_lower`}
              fill={featureInfo.color}
              fillOpacity={0.0}
              stroke="none"
              legendType="none"
            />

            {/* Historical line */}
            <Line
              dataKey={selectedFeature}
              stroke={featureInfo.color}
              strokeWidth={2}
              dot={false}
              name={`${featureInfo.label} (Historical)`}
              connectNulls={false}
            />

            {/* Forecast line (dashed) */}
            <Line
              dataKey={`${selectedFeature}_forecast`}
              stroke={featureInfo.color}
              strokeWidth={2}
              strokeDasharray="5 3"
              dot={false}
              name={`${featureInfo.label} (LSTM Forecast)`}
              connectNulls={false}
            />

            {/* Forecast boundary marker */}
            {history.length > 0 && (
              <ReferenceLine
                x={history.slice(-1)[0]
                  ? new Date(history.slice(-1)[0].timestamp).toLocaleTimeString(
                      [],
                      { hour: "2-digit", minute: "2-digit" }
                    )
                  : undefined}
                stroke="#6b7280"
                strokeDasharray="3 3"
                label={{
                  value: "Now",
                  fill: "#6b7280",
                  fontSize: 10,
                  position: "top",
                }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      )}

      {/* Model Info */}
      {forecast && (
        <div className="mt-3 flex items-center gap-4 text-xs text-gray-500">
          <span>Model: <span className="text-gray-400">{forecast.model_version}</span></span>
          <span>Horizon: <span className="text-gray-400">{forecast.horizon} × 5min steps</span></span>
          <span>Features: <span className="text-gray-400">{forecast.feature_cols?.length}</span></span>
        </div>
      )}
    </div>
  );
};

export default LSTMForecastChart;
