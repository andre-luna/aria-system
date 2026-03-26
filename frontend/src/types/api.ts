// ARIA API Types — mirrors backend Pydantic schemas

export type AlertLevel = 'normal' | 'warning' | 'critical'
export type FaultType =
  | 'refrigerant_leak'
  | 'condenser_fouling'
  | 'bearing_wear'
  | 'unknown'
  | null

export interface SensorReading {
  id: number
  chiller_id: string
  timestamp: string
  suction_pressure: number
  discharge_pressure: number
  oil_pressure: number
  suction_temp: number
  discharge_temp: number
  cooling_water_in_temp: number
  cooling_water_out_temp: number
  compressor_current: number
  anomaly_score: number | null
  is_anomaly: boolean
  fault_type: FaultType
  inference_latency_ms: number | null
}

export interface IngestResponse {
  reading_id: number
  chiller_id: string
  timestamp: string
  anomaly_score: number
  is_anomaly: boolean
  alert_level: AlertLevel
  fault_type: FaultType
  inference_latency_ms: number
  message: string
}

export interface PredictionResponse {
  chiller_id: string
  anomaly_score: number
  is_anomaly: boolean
  confidence: 'low' | 'medium' | 'high'
  fault_type: FaultType
  alert_level: AlertLevel
  inference_latency_ms: number
  model_version: string
}

export interface ChillerStatus {
  chiller_id: string
  chiller_name: string
  is_online: boolean
  last_reading_at: string | null
  current_anomaly_score: number | null
  is_anomaly: boolean
  alert_level: AlertLevel
  active_fault_type: FaultType
  readings_last_hour: number
  anomalies_last_hour: number
}

export interface DashboardSummary {
  total_chillers: number
  online_chillers: number
  active_anomalies: number
  anomaly_rate_last_hour: number
  total_readings_today: number
  chillers: ChillerStatus[]
}

export interface TimeSeriesPoint {
  timestamp: string
  value: number
  is_anomaly: boolean
}

export interface SensorTimeSeries {
  chiller_id: string
  sensor_name: string
  unit: string
  data: TimeSeriesPoint[]
}

export interface HealthResponse {
  status: string
  version: string
  environment: string
  database_connected: boolean
  model_loaded: boolean
  uptime_seconds: number
}
