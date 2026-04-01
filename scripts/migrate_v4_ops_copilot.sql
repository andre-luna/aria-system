-- =============================================================================
-- ARIA Ops Copilot (V4) — Database Migration
-- =============================================================================
-- Introduces the decision-support layer data model:
--   copilot_events       → Prioritized operational events
--   recommendations      → AI-generated suggested actions
--   playbooks            → Structured procedures / checklists
--   playbook_steps       → Individual steps within a playbook
--   playbook_executions  → Instances of playbooks being executed
--   playbook_step_logs   → Per-step execution state
--   feedback             → Human evaluation of recommendations
--   decision_logs        → Full audit trail of decisions taken
--   document_references  → Links between events/recs and RAG documents
-- =============================================================================

-- Enable uuid generation
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- -----------------------------------------------------------------------------
-- 1. COPILOT EVENTS
-- Represents a prioritized operational event requiring attention.
-- Sourced from ARIA Core anomalies, forecasts, or manual triggers.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS copilot_events (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type         VARCHAR(50) NOT NULL,   -- 'anomaly' | 'forecast' | 'drift' | 'manual'
    source_id           VARCHAR(255),            -- FK to anomaly_events or forecast record
    chiller_id          VARCHAR(50) NOT NULL,
    fault_type          VARCHAR(100),
    severity            VARCHAR(20) NOT NULL DEFAULT 'medium',  -- 'low' | 'medium' | 'high' | 'critical'
    priority_score      FLOAT NOT NULL DEFAULT 0.0,   -- 0.0 – 1.0 composite risk score
    urgency_score       FLOAT NOT NULL DEFAULT 0.0,   -- 0.0 – 1.0 time-sensitivity score
    impact_score        FLOAT NOT NULL DEFAULT 0.0,   -- 0.0 – 1.0 business impact score
    handling_tier       VARCHAR(20) NOT NULL DEFAULT 'monitor', -- 'monitor' | 'investigate' | 'act_now' | 'escalate'
    status              VARCHAR(30) NOT NULL DEFAULT 'open',    -- 'open' | 'in_progress' | 'resolved' | 'dismissed'
    top_hypothesis      TEXT,
    hypothesis_confidence FLOAT,
    signal_snapshot     JSONB,   -- Raw sensor readings at event time
    context_summary     TEXT,    -- Aggregated context text for LLM grounding
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at         TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_copilot_events_chiller ON copilot_events(chiller_id);
CREATE INDEX IF NOT EXISTS idx_copilot_events_status ON copilot_events(status);
CREATE INDEX IF NOT EXISTS idx_copilot_events_priority ON copilot_events(priority_score DESC);
CREATE INDEX IF NOT EXISTS idx_copilot_events_created ON copilot_events(created_at DESC);

-- -----------------------------------------------------------------------------
-- 2. RECOMMENDATIONS
-- AI-generated suggested actions for a given event.
-- Each event can have multiple recommendations (immediate, investigative, mitigating).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id            UUID NOT NULL REFERENCES copilot_events(id) ON DELETE CASCADE,
    rec_type            VARCHAR(30) NOT NULL,  -- 'immediate' | 'investigate' | 'mitigate' | 'escalate'
    action_text         TEXT NOT NULL,
    rationale           TEXT NOT NULL,
    risk_if_ignored     TEXT,
    confidence_score    FLOAT NOT NULL DEFAULT 0.0,  -- 0.0 – 1.0
    grounding_sources   JSONB,   -- List of document chunks used as evidence
    technical_explanation TEXT,
    executive_summary   TEXT,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending',  -- 'pending' | 'accepted' | 'rejected' | 'superseded'
    generated_by        VARCHAR(50) DEFAULT 'llm_orchestrator',
    model_version       VARCHAR(50),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_recommendations_event ON recommendations(event_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_status ON recommendations(status);

-- -----------------------------------------------------------------------------
-- 3. PLAYBOOKS
-- Reusable structured procedures triggered for specific fault patterns.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS playbooks (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(200) NOT NULL UNIQUE,
    description         TEXT,
    fault_types         TEXT[],   -- Fault types this playbook applies to
    severity_levels     TEXT[],   -- Severity levels this applies to
    estimated_duration_min INT,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    version             VARCHAR(20) NOT NULL DEFAULT '1.0',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- 4. PLAYBOOK STEPS
-- Individual steps within a playbook.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS playbook_steps (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    playbook_id         UUID NOT NULL REFERENCES playbooks(id) ON DELETE CASCADE,
    step_order          INT NOT NULL,
    title               VARCHAR(300) NOT NULL,
    description         TEXT NOT NULL,
    step_type           VARCHAR(30) NOT NULL DEFAULT 'action',  -- 'action' | 'check' | 'decision' | 'escalate'
    expected_evidence   TEXT,    -- What the operator should document
    is_critical         BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE(playbook_id, step_order)
);

-- -----------------------------------------------------------------------------
-- 5. PLAYBOOK EXECUTIONS
-- An instance of a playbook being executed for a specific event.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS playbook_executions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id            UUID NOT NULL REFERENCES copilot_events(id) ON DELETE CASCADE,
    playbook_id         UUID NOT NULL REFERENCES playbooks(id),
    triggered_by        VARCHAR(100),   -- User who triggered or 'auto'
    status              VARCHAR(30) NOT NULL DEFAULT 'in_progress',  -- 'in_progress' | 'completed' | 'aborted'
    current_step        INT NOT NULL DEFAULT 1,
    completion_notes    TEXT,
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_pb_executions_event ON playbook_executions(event_id);

-- -----------------------------------------------------------------------------
-- 6. PLAYBOOK STEP LOGS
-- Per-step execution state and evidence collected.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS playbook_step_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id        UUID NOT NULL REFERENCES playbook_executions(id) ON DELETE CASCADE,
    step_id             UUID NOT NULL REFERENCES playbook_steps(id),
    step_order          INT NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending',  -- 'pending' | 'done' | 'skipped' | 'failed'
    evidence_text       TEXT,
    operator_notes      TEXT,
    completed_by        VARCHAR(100),
    completed_at        TIMESTAMPTZ
);

-- -----------------------------------------------------------------------------
-- 7. FEEDBACK
-- Human evaluation of AI recommendations — the human-in-the-loop record.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id   UUID NOT NULL REFERENCES recommendations(id) ON DELETE CASCADE,
    event_id            UUID NOT NULL REFERENCES copilot_events(id) ON DELETE CASCADE,
    decision            VARCHAR(20) NOT NULL,   -- 'accepted' | 'rejected' | 'modified'
    justification       TEXT,
    modified_action     TEXT,   -- If operator modified the recommendation
    operator_id         VARCHAR(100),
    operator_role       VARCHAR(50),  -- 'operator' | 'engineer' | 'manager'
    usefulness_rating   INT CHECK (usefulness_rating BETWEEN 1 AND 5),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_feedback_recommendation ON feedback(recommendation_id);
CREATE INDEX IF NOT EXISTS idx_feedback_event ON feedback(event_id);

-- -----------------------------------------------------------------------------
-- 8. DECISION LOGS
-- Full audit trail of all decisions and state transitions in the Copilot.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS decision_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id            UUID REFERENCES copilot_events(id),
    entity_type         VARCHAR(50) NOT NULL,   -- 'event' | 'recommendation' | 'playbook_execution' | 'feedback'
    entity_id           UUID NOT NULL,
    action              VARCHAR(100) NOT NULL,  -- e.g., 'event_created', 'recommendation_accepted', 'playbook_started'
    actor               VARCHAR(100),           -- User or system component
    previous_state      VARCHAR(50),
    new_state           VARCHAR(50),
    extra_metadata      JSONB,             -- renamed from 'metadata' (conflicts with SQLAlchemy Base.metadata)
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_decision_logs_event ON decision_logs(event_id);
CREATE INDEX IF NOT EXISTS idx_decision_logs_created ON decision_logs(created_at DESC);

-- -----------------------------------------------------------------------------
-- 9. DOCUMENT REFERENCES
-- Links between events/recommendations and RAG document chunks used as evidence.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS document_references (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type         VARCHAR(50) NOT NULL,   -- 'event' | 'recommendation'
    entity_id           UUID NOT NULL,
    document_name       VARCHAR(300) NOT NULL,
    chunk_text          TEXT NOT NULL,
    relevance_score     FLOAT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_doc_refs_entity ON document_references(entity_type, entity_id);

-- -----------------------------------------------------------------------------
-- 10. SEED DATA — Default Playbooks for NH3 Chiller Faults
-- -----------------------------------------------------------------------------
INSERT INTO playbooks (id, name, description, fault_types, severity_levels, estimated_duration_min, version)
VALUES
(
    gen_random_uuid(),
    'NH3 Refrigerant Leak Response',
    'Structured response procedure for detected or suspected ammonia refrigerant leak in chiller system.',
    ARRAY['refrigerant_leak', 'low_suction_pressure'],
    ARRAY['high', 'critical'],
    45,
    '1.0'
),
(
    gen_random_uuid(),
    'Condenser Fouling Investigation',
    'Step-by-step procedure to diagnose and address condenser fouling causing high discharge pressure.',
    ARRAY['condenser_fouling', 'high_discharge_pressure'],
    ARRAY['medium', 'high'],
    30,
    '1.0'
),
(
    gen_random_uuid(),
    'Compressor Bearing Wear Assessment',
    'Diagnostic procedure for suspected compressor bearing wear indicated by abnormal current and vibration.',
    ARRAY['bearing_wear', 'compressor_fault'],
    ARRAY['medium', 'high', 'critical'],
    60,
    '1.0'
),
(
    gen_random_uuid(),
    'General Anomaly Triage',
    'Initial triage procedure for unclassified anomalies. Establishes baseline and escalation path.',
    ARRAY['unknown', 'general_anomaly'],
    ARRAY['low', 'medium'],
    20,
    '1.0'
)
ON CONFLICT (name) DO NOTHING;

-- Add steps for NH3 Refrigerant Leak Response
WITH pb AS (SELECT id FROM playbooks WHERE name = 'NH3 Refrigerant Leak Response' LIMIT 1)
INSERT INTO playbook_steps (playbook_id, step_order, title, description, step_type, expected_evidence, is_critical)
SELECT
    pb.id, step_order, title, description, step_type, expected_evidence, is_critical
FROM pb, (VALUES
    (1, 'Verify Alarm and Isolate Area', 'Confirm leak alarm via NH3 gas detectors. Immediately restrict access to the affected area. Activate emergency ventilation.', 'action', 'Alarm confirmation log, area isolation record', TRUE),
    (2, 'Check Suction Pressure Trend', 'Review suction pressure readings over the last 30 minutes. A sustained drop below 1.5 bar indicates significant refrigerant loss.', 'check', 'Screenshot of suction pressure trend', TRUE),
    (3, 'Inspect Sight Glass and Oil Level', 'Visually inspect refrigerant sight glass for bubbles or discoloration. Check oil level in compressor crankcase.', 'check', 'Observation notes with timestamp', FALSE),
    (4, 'Assess Leak Source', 'Use NH3 leak detector to identify the leak source: shaft seal, relief valve, flange connections, or evaporator coils.', 'action', 'Leak source identified and documented', TRUE),
    (5, 'Decision: Isolate or Shutdown', 'If leak is minor and source is identified: isolate the affected circuit. If leak is major or source is unknown: initiate full system shutdown.', 'decision', 'Decision documented with justification', TRUE),
    (6, 'Notify Maintenance and Safety Team', 'Alert maintenance team and safety officer. If NH3 concentration exceeds 25 ppm: notify emergency response.', 'escalate', 'Notification records with timestamps', TRUE),
    (7, 'Document and Close', 'Document all findings, actions taken, and current system state. Update maintenance log.', 'action', 'Completed maintenance log entry', FALSE)
) AS steps(step_order, title, description, step_type, expected_evidence, is_critical);

-- Add steps for Condenser Fouling Investigation
WITH pb AS (SELECT id FROM playbooks WHERE name = 'Condenser Fouling Investigation' LIMIT 1)
INSERT INTO playbook_steps (playbook_id, step_order, title, description, step_type, expected_evidence, is_critical)
SELECT
    pb.id, step_order, title, description, step_type, expected_evidence, is_critical
FROM pb, (VALUES
    (1, 'Confirm High Discharge Pressure', 'Verify discharge pressure is above 16 bar and has been trending upward over the past 24 hours.', 'check', 'Pressure trend screenshot', FALSE),
    (2, 'Check Condenser Water Flow', 'Verify cooling water flow rate and inlet/outlet temperatures. Low flow or high inlet temperature can mimic fouling.', 'check', 'Flow rate and temperature readings', FALSE),
    (3, 'Calculate Approach Temperature', 'Calculate condenser approach temperature (condensing temp - cooling water outlet temp). Values > 3°C indicate fouling.', 'action', 'Calculated approach temperature value', TRUE),
    (4, 'Visual Inspection of Condenser', 'Inspect condenser tubes for visible scale, biofilm, or debris. Check strainer for blockage.', 'check', 'Inspection notes and photos if possible', FALSE),
    (5, 'Schedule Cleaning', 'If fouling is confirmed, schedule condenser tube cleaning. Estimate performance recovery and document in maintenance plan.', 'action', 'Maintenance work order created', FALSE)
) AS steps(step_order, title, description, step_type, expected_evidence, is_critical);

-- Add steps for General Anomaly Triage
WITH pb AS (SELECT id FROM playbooks WHERE name = 'General Anomaly Triage' LIMIT 1)
INSERT INTO playbook_steps (playbook_id, step_order, title, description, step_type, expected_evidence, is_critical)
SELECT
    pb.id, step_order, title, description, step_type, expected_evidence, is_critical
FROM pb, (VALUES
    (1, 'Review Anomaly Score and Signals', 'Check the anomaly score and identify which sensors are most deviated from baseline. Review the last 2 hours of data.', 'check', 'List of deviated sensors with values', FALSE),
    (2, 'Compare with Historical Events', 'Search the incident history for similar anomaly patterns on this chiller. Note any recurring patterns.', 'action', 'Historical comparison notes', FALSE),
    (3, 'Physical Inspection', 'Perform a visual and auditory inspection of the chiller. Check for unusual sounds, vibrations, or visible issues.', 'check', 'Inspection notes with timestamp', FALSE),
    (4, 'Classify and Escalate or Monitor', 'Based on findings, classify the anomaly (known fault type or unknown). Escalate to engineering if classification is unclear.', 'decision', 'Classification decision documented', TRUE)
) AS steps(step_order, title, description, step_type, expected_evidence, is_critical);

-- Trigger to auto-update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_copilot_events_updated_at
    BEFORE UPDATE ON copilot_events
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_playbooks_updated_at
    BEFORE UPDATE ON playbooks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
