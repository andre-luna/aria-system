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

// ─── V4 Ops Copilot Types ─────────────────────────────────────────────────────

export type SeverityLevel = 'low' | 'medium' | 'high' | 'critical'
export type HandlingTier = 'monitor' | 'investigate' | 'act_now' | 'escalate'
export type EventStatus = 'open' | 'in_progress' | 'resolved' | 'dismissed'
export type RecStatus = 'pending' | 'accepted' | 'rejected' | 'modified'

export interface EventQueueItem {
  id: string
  chiller_id: string
  fault_type: string | null
  severity: SeverityLevel
  priority_score: number
  urgency_score: number
  handling_tier: HandlingTier
  status: EventStatus
  top_hypothesis: string | null
  created_at: string
}

export interface EventQueueResponse {
  events: EventQueueItem[]
  total: number
  open_count: number
  critical_count: number
  act_now_count: number
}

export interface GroundingSource {
  document_name: string
  chunk_text: string
  relevance_score: number
}

export interface Recommendation {
  id: string
  rec_type: 'immediate' | 'investigate' | 'mitigate' | 'escalate'
  action_text: string
  rationale: string
  risk_if_ignored: string | null
  confidence_score: number
  grounding_sources: GroundingSource[] | null
  technical_explanation: string | null
  executive_summary: string | null
  status: RecStatus
}

export interface EventDetailResponse {
  event: EventQueueItem & {
    impact_score: number
    hypothesis_confidence: number | null
    context_summary: string | null
  }
  recommendations: Recommendation[]
  suggested_playbook: {
    id: string
    name: string
    step_count: number
    estimated_duration_min: number | null
  } | null
  feedback_summary: {
    total: number
    accepted: number
    rejected: number
    acceptance_rate: number
  } | null
}

export interface AnalyzeEventRequest {
  event_id: string
}

export interface AnalyzeEventResponse {
  event_id: string
  status: string
  recommendations_generated: number
  analysis_duration_ms: number
}

export interface PlaybookSummary {
  id: string
  name: string
  description: string | null
  fault_types: string[] | null
  severity_levels: string[] | null
  estimated_duration_min: number | null
  is_active: boolean
  version: string
}

export interface PlaybookListResponse {
  playbooks: PlaybookSummary[]
  total: number
}

export interface PlaybookStep {
  step_order: number
  title: string
  instructions: string
  expected_outcome: string | null
  safety_notes: string | null
  is_critical: boolean
}

export interface PlaybookDetailResponse extends PlaybookSummary {
  steps: PlaybookStep[]
}

export interface PlaybookExecutionCreate {
  playbook_id: string
  event_id: string
  operator_id?: string
}

export interface PlaybookExecutionResponse {
  id: string
  playbook_id: string
  event_id: string
  status: string
  current_step: number
  started_at: string
}

export interface FeedbackCreate {
  rating: 'accepted' | 'rejected' | 'modified'
  comment?: string
  modified_action?: string
}

export interface FeedbackResponse {
  id: string
  recommendation_id: string
  rating: string
  comment: string | null
  created_at: string
}

export interface FeedbackSummary {
  total: number
  accepted: number
  rejected: number
  modified: number
  acceptance_rate: number
}

export interface ExecutiveSummaryResponse {
  period: string
  generated_at: string
  total_events: number
  open_events: number
  critical_events: number
  resolved_events: number
  top_risks: Array<{
    chiller_id: string
    fault_type: string | null
    severity: string
    priority_score: number
    top_hypothesis: string | null
  }>
  narrative: string
  key_actions: string[]
  blockers: string[]
  next_steps: string[]
  acceptance_rate: number | null
}

export interface AuditLogResponse {
  logs: Array<{
    id: string
    entity_type: string
    action: string
    actor: string | null
    previous_state: string | null
    new_state: string | null
    created_at: string
  }>
  total: number
}
