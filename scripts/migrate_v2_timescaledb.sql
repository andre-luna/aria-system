-- ============================================================================
-- ARIA V2 — TimescaleDB Migration
-- Migrates sensor_readings from plain PostgreSQL to a TimescaleDB hypertable
-- and creates continuous aggregates for dashboard performance.
--
-- Run after: docker-compose up timescaledb
-- Usage: psql $DATABASE_URL -f scripts/migrate_v2_timescaledb.sql
-- ============================================================================

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- ── 1. Rename existing table (backup) ────────────────────────────────────────
ALTER TABLE IF EXISTS sensor_readings RENAME TO sensor_readings_v1_backup;

-- ── 2. Create new hypertable-ready sensor_readings ───────────────────────────
CREATE TABLE IF NOT EXISTS sensor_readings (
    -- Primary key uses composite (time, id) for optimal TimescaleDB chunking
    time                    TIMESTAMPTZ     NOT NULL,
    id                      BIGSERIAL,
    chiller_id              VARCHAR(50)     NOT NULL,

    -- Core sensor measurements
    suction_pressure        FLOAT           NOT NULL,
    discharge_pressure      FLOAT           NOT NULL,
    oil_pressure            FLOAT           NOT NULL,
    suction_temp            FLOAT           NOT NULL,
    discharge_temp          FLOAT           NOT NULL,
    cooling_water_in_temp   FLOAT           NOT NULL,
    cooling_water_out_temp  FLOAT           NOT NULL,
    compressor_current      FLOAT           NOT NULL,

    -- Engineered features (computed at ingest time for query performance)
    compression_ratio       FLOAT           GENERATED ALWAYS AS (discharge_pressure / NULLIF(suction_pressure, 0)) STORED,
    temp_delta_condenser    FLOAT           GENERATED ALWAYS AS (cooling_water_out_temp - cooling_water_in_temp) STORED,
    superheat               FLOAT           GENERATED ALWAYS AS (suction_temp - (-33.35)) STORED, -- NH3 boiling point at 1 bar

    -- ML inference results
    anomaly_score           FLOAT,
    is_anomaly              BOOLEAN         DEFAULT FALSE,
    alert_level             VARCHAR(20)     DEFAULT 'normal',
    fault_type              VARCHAR(50),

    -- Metadata
    fault_type_simulated    VARCHAR(50),
    fault_severity          FLOAT           DEFAULT 0.0,
    model_version           VARCHAR(20)     DEFAULT 'v1',

    PRIMARY KEY (time, id)
);

-- ── 3. Convert to TimescaleDB hypertable ─────────────────────────────────────
-- Partition by time with 1-day chunks (optimal for our write volume)
SELECT create_hypertable(
    'sensor_readings',
    'time',
    chunk_time_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

-- ── 4. Migrate data from backup ───────────────────────────────────────────────
INSERT INTO sensor_readings (
    time, chiller_id,
    suction_pressure, discharge_pressure, oil_pressure,
    suction_temp, discharge_temp,
    cooling_water_in_temp, cooling_water_out_temp,
    compressor_current,
    anomaly_score, is_anomaly, alert_level, fault_type,
    fault_type_simulated, fault_severity, model_version
)
SELECT
    timestamp_utc, chiller_id,
    suction_pressure, discharge_pressure, oil_pressure,
    suction_temp, discharge_temp,
    cooling_water_in_temp, cooling_water_out_temp,
    compressor_current,
    anomaly_score, is_anomaly, alert_level, fault_type,
    fault_type_simulated, fault_severity, model_version
FROM sensor_readings_v1_backup
ON CONFLICT DO NOTHING;

-- ── 5. Indexes for common query patterns ─────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_sr_chiller_time
    ON sensor_readings (chiller_id, time DESC);

CREATE INDEX IF NOT EXISTS idx_sr_anomaly_time
    ON sensor_readings (is_anomaly, time DESC)
    WHERE is_anomaly = TRUE;

CREATE INDEX IF NOT EXISTS idx_sr_alert_level
    ON sensor_readings (alert_level, time DESC)
    WHERE alert_level != 'normal';

-- ── 6. Continuous Aggregates (materialized views refreshed automatically) ────

-- 5-minute averages for real-time dashboard
CREATE MATERIALIZED VIEW IF NOT EXISTS sensor_readings_5min
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('5 minutes', time) AS bucket,
    chiller_id,
    AVG(suction_pressure)       AS avg_suction_pressure,
    AVG(discharge_pressure)     AS avg_discharge_pressure,
    AVG(oil_pressure)           AS avg_oil_pressure,
    AVG(suction_temp)           AS avg_suction_temp,
    AVG(discharge_temp)         AS avg_discharge_temp,
    AVG(cooling_water_in_temp)  AS avg_cw_in_temp,
    AVG(cooling_water_out_temp) AS avg_cw_out_temp,
    AVG(compressor_current)     AS avg_current,
    AVG(anomaly_score)          AS avg_anomaly_score,
    MAX(anomaly_score)          AS max_anomaly_score,
    SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) AS anomaly_count,
    COUNT(*)                    AS reading_count
FROM sensor_readings
GROUP BY bucket, chiller_id
WITH NO DATA;

-- 1-hour aggregates for trend analysis
CREATE MATERIALIZED VIEW IF NOT EXISTS sensor_readings_1h
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 hour', time) AS bucket,
    chiller_id,
    AVG(suction_pressure)       AS avg_suction_pressure,
    AVG(discharge_pressure)     AS avg_discharge_pressure,
    AVG(compressor_current)     AS avg_current,
    AVG(anomaly_score)          AS avg_anomaly_score,
    MAX(anomaly_score)          AS max_anomaly_score,
    SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) AS anomaly_count,
    COUNT(*)                    AS reading_count,
    -- Operational efficiency proxy: lower compression ratio = better efficiency
    AVG(compression_ratio)      AS avg_compression_ratio
FROM sensor_readings
GROUP BY bucket, chiller_id
WITH NO DATA;

-- ── 7. Refresh policies (auto-refresh every 5 minutes) ───────────────────────
SELECT add_continuous_aggregate_policy('sensor_readings_5min',
    start_offset => INTERVAL '1 hour',
    end_offset   => INTERVAL '5 minutes',
    schedule_interval => INTERVAL '5 minutes');

SELECT add_continuous_aggregate_policy('sensor_readings_1h',
    start_offset => INTERVAL '3 days',
    end_offset   => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour');

-- ── 8. Data retention policy (keep raw data for 90 days) ─────────────────────
SELECT add_retention_policy('sensor_readings', INTERVAL '90 days');

-- ── 9. Forecasting results table ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS forecast_results (
    id              BIGSERIAL       PRIMARY KEY,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    chiller_id      VARCHAR(50)     NOT NULL,
    sensor_name     VARCHAR(50)     NOT NULL,
    model_name      VARCHAR(50)     NOT NULL,   -- 'prophet' | 'lstm'
    model_version   VARCHAR(20)     NOT NULL,
    horizon_hours   INT             NOT NULL,   -- how far ahead (e.g., 24h)

    -- Forecast values (JSON array of {ds, yhat, yhat_lower, yhat_upper})
    forecast_json   JSONB           NOT NULL,

    -- Time-to-failure estimate (NULL if no threshold breach predicted)
    ttf_hours       FLOAT,
    threshold_value FLOAT,
    threshold_sensor VARCHAR(50)
);

CREATE INDEX IF NOT EXISTS idx_forecast_chiller_created
    ON forecast_results (chiller_id, created_at DESC);

-- ── 10. Drift monitoring results table ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS drift_reports (
    id                  BIGSERIAL       PRIMARY KEY,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    chiller_id          VARCHAR(50),            -- NULL = fleet-wide report
    report_type         VARCHAR(30)     NOT NULL, -- 'data_drift' | 'target_drift' | 'model_performance'
    window_start        TIMESTAMPTZ     NOT NULL,
    window_end          TIMESTAMPTZ     NOT NULL,

    -- Evidently AI report (full JSON)
    report_json         JSONB           NOT NULL,

    -- Summary metrics
    drift_detected      BOOLEAN         NOT NULL DEFAULT FALSE,
    drift_score         FLOAT,
    drifted_features    TEXT[],         -- list of features that drifted
    alert_triggered     BOOLEAN         NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_drift_created
    ON drift_reports (created_at DESC);

-- ── 11. MLflow experiment tracking reference table ───────────────────────────
-- Lightweight table linking ARIA model versions to MLflow run IDs
CREATE TABLE IF NOT EXISTS model_registry (
    id              BIGSERIAL       PRIMARY KEY,
    registered_at   TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    model_name      VARCHAR(50)     NOT NULL,   -- 'isolation_forest' | 'prophet' | 'lstm'
    model_version   VARCHAR(20)     NOT NULL,
    mlflow_run_id   VARCHAR(100),
    mlflow_model_uri VARCHAR(200),
    is_active       BOOLEAN         NOT NULL DEFAULT FALSE,
    metrics         JSONB,                      -- f1, precision, recall, etc.
    parameters      JSONB                       -- n_estimators, contamination, etc.
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_model_registry_active
    ON model_registry (model_name, is_active)
    WHERE is_active = TRUE;

-- ── Done ──────────────────────────────────────────────────────────────────────
DO $$
BEGIN
    RAISE NOTICE 'ARIA V2 TimescaleDB migration completed successfully.';
    RAISE NOTICE '  - sensor_readings converted to hypertable (1-day chunks)';
    RAISE NOTICE '  - Continuous aggregates: 5min, 1h';
    RAISE NOTICE '  - New tables: forecast_results, drift_reports, model_registry';
END $$;
