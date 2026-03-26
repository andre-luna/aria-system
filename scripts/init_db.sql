-- ARIA Database Initialization Script
-- PostgreSQL schema for NH₃ chiller sensor data
-- Designed for TimescaleDB migration in V2 (see ADR-003)

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ---------------------------------------------------------------------------
-- Core Tables
-- ---------------------------------------------------------------------------

-- Chillers registry
CREATE TABLE IF NOT EXISTS chillers (
    id          VARCHAR(50) PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    location    VARCHAR(200),
    capacity_tr FLOAT,           -- Tons of Refrigeration
    refrigerant VARCHAR(20) DEFAULT 'NH3',
    installed_at TIMESTAMPTZ,
    notes       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Sensor readings (time-series data)
-- NOTE: This table is designed for TimescaleDB hypertable conversion in V2.
-- The (chiller_id, timestamp) composite index supports the most common query pattern.
CREATE TABLE IF NOT EXISTS sensor_readings (
    id                      BIGSERIAL,
    chiller_id              VARCHAR(50) NOT NULL REFERENCES chillers(id),
    timestamp               TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Pressure sensors (bar)
    suction_pressure        FLOAT NOT NULL,
    discharge_pressure      FLOAT NOT NULL,
    oil_pressure            FLOAT NOT NULL,

    -- Temperature sensors (°C)
    suction_temp            FLOAT NOT NULL,
    discharge_temp          FLOAT NOT NULL,
    cooling_water_in_temp   FLOAT NOT NULL,
    cooling_water_out_temp  FLOAT NOT NULL,

    -- Electrical
    compressor_current      FLOAT NOT NULL,

    -- ML inference results (populated by ARIA inference service)
    anomaly_score           FLOAT,
    is_anomaly              BOOLEAN DEFAULT FALSE,
    fault_type              VARCHAR(50),
    inference_latency_ms    FLOAT,

    -- Metadata
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (id, timestamp)  -- Composite PK for TimescaleDB compatibility
);

-- Index for time-range queries (most common dashboard access pattern)
CREATE INDEX IF NOT EXISTS idx_sensor_readings_chiller_time
    ON sensor_readings (chiller_id, timestamp DESC);

-- Index for anomaly queries (alert dashboard)
CREATE INDEX IF NOT EXISTS idx_sensor_readings_anomaly
    ON sensor_readings (chiller_id, timestamp DESC)
    WHERE is_anomaly = TRUE;

-- ---------------------------------------------------------------------------
-- Anomaly Events (aggregated view of anomaly incidents)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS anomaly_events (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    chiller_id      VARCHAR(50) NOT NULL REFERENCES chillers(id),
    started_at      TIMESTAMPTZ NOT NULL,
    resolved_at     TIMESTAMPTZ,
    fault_type      VARCHAR(50),
    max_severity    FLOAT DEFAULT 0.0,
    reading_count   INT DEFAULT 0,
    acknowledged    BOOLEAN DEFAULT FALSE,
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_anomaly_events_chiller
    ON anomaly_events (chiller_id, started_at DESC);

-- ---------------------------------------------------------------------------
-- Model Registry (lightweight — MLflow added in V2)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS model_versions (
    id              SERIAL PRIMARY KEY,
    model_name      VARCHAR(100) NOT NULL,
    version         VARCHAR(20) NOT NULL,
    model_type      VARCHAR(50) NOT NULL,  -- 'isolation_forest', 'autoencoder', etc.
    artifact_path   VARCHAR(500),
    metrics         JSONB,                  -- {'precision': 0.91, 'recall': 0.87, ...}
    parameters      JSONB,                  -- {'n_estimators': 200, 'contamination': 0.02}
    is_active       BOOLEAN DEFAULT FALSE,
    trained_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (model_name, version)
);

-- ---------------------------------------------------------------------------
-- Seed Data
-- ---------------------------------------------------------------------------

INSERT INTO chillers (id, name, location, capacity_tr, refrigerant, installed_at)
VALUES
    ('CHILLER-001', 'Chiller A - Sala de Máquinas Norte', 'Planta Industrial - Bloco A', 500, 'NH3', '2020-03-15'),
    ('CHILLER-002', 'Chiller B - Sala de Máquinas Norte', 'Planta Industrial - Bloco A', 500, 'NH3', '2020-03-15'),
    ('CHILLER-003', 'Chiller C - Sala de Máquinas Sul', 'Planta Industrial - Bloco B', 350, 'NH3', '2022-07-01')
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- V2 Migration Comments (for documentation purposes)
-- ---------------------------------------------------------------------------

-- To enable TimescaleDB in V2:
-- CREATE EXTENSION IF NOT EXISTS timescaledb;
-- SELECT create_hypertable('sensor_readings', 'timestamp', chunk_time_interval => INTERVAL '1 day');
-- SELECT add_compression_policy('sensor_readings', INTERVAL '7 days');
-- SELECT add_retention_policy('sensor_readings', INTERVAL '2 years');
-- CREATE MATERIALIZED VIEW sensor_hourly_avg
--     WITH (timescaledb.continuous) AS
--     SELECT chiller_id,
--            time_bucket('1 hour', timestamp) AS hour,
--            AVG(suction_pressure) AS avg_suction_pressure,
--            AVG(discharge_pressure) AS avg_discharge_pressure,
--            AVG(compressor_current) AS avg_compressor_current,
--            COUNT(*) AS reading_count,
--            SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) AS anomaly_count
--     FROM sensor_readings
--     GROUP BY chiller_id, hour;
