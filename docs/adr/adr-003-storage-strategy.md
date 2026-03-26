# ADR-003: Storage Strategy — PostgreSQL V1, TimescaleDB V2

**Status:** Accepted  
**Date:** 2026-03-25  
**Author:** André Leardine  

---

## Context

ARIA stores time-series sensor data from NH₃ refrigeration equipment. The storage layer must support:

1. **Write throughput:** V1 target is 1 reading per sensor per 5 seconds = ~100 readings/min per chiller. For a 10-chiller installation, that's ~1,000 readings/min or ~1.4M readings/day.
2. **Read patterns:** Dashboard queries need the last N readings per sensor (time-range queries), anomaly history, and aggregated statistics (hourly/daily averages).
3. **Evolvability:** The storage layer must be upgradeable to handle higher throughput and more complex time-series queries without rewriting the application.

## Options Considered

| Database | Type | Time-Series Optimization | Operational Complexity | V1 Fit |
|---|---|---|---|---|
| **PostgreSQL** | Relational | None (manual partitioning) | Low | ✅ |
| **PostgreSQL + TimescaleDB** | Relational + Time-Series | Automatic chunk compression, continuous aggregates | Low (extension) | ✅ (V2) |
| **InfluxDB** | Time-Series Native | High | Medium | ❌ (V1) |
| **QuestDB** | Time-Series Native | Very High | Medium | ❌ (V1) |
| **MongoDB** | Document | None | Low | ❌ |

## Decision

**PostgreSQL** for V1. **TimescaleDB** (PostgreSQL extension) added in V2.

## Rationale

**Why PostgreSQL for V1?**

PostgreSQL handles our V1 write volume (< 1,000 readings/min) without any optimization. A standard `sensor_readings` table with a `timestamp` index is sufficient. The benefits:

- **Zero additional infrastructure.** PostgreSQL is a single Docker container.
- **Familiar tooling.** SQLAlchemy, psycopg2, Alembic — the entire Python ecosystem works out of the box.
- **ACID compliance.** Sensor data integrity matters. We don't want partial writes.
- **Easy migration path.** TimescaleDB is a PostgreSQL extension. Enabling it in V2 requires `CREATE EXTENSION timescaledb` and converting the table to a hypertable — the application layer (SQLAlchemy models, queries) does not change.

**Why TimescaleDB in V2 instead of V1?**

TimescaleDB adds significant value at scale: automatic time-based partitioning (chunks), native compression (10x storage reduction), `time_bucket()` for efficient aggregations, and continuous aggregates for pre-computed rollups. But these benefits are not needed at V1 volumes. Adding TimescaleDB in V1 would add setup complexity without measurable benefit. The migration in V2 is a one-time operation that takes < 5 minutes.

**Why not InfluxDB?**

InfluxDB is purpose-built for time-series data and would outperform PostgreSQL at high throughput. However, it introduces a separate query language (InfluxQL/Flux), a different data model (measurements, tags, fields), and a separate operational stack. The cost of this complexity is not justified for V1. If ARIA scales to 100+ chillers with 1-second sampling intervals (> 50,000 readings/min), InfluxDB or QuestDB would be worth evaluating.

## Schema Design

```sql
-- V1 Schema
CREATE TABLE sensor_readings (
    id          BIGSERIAL PRIMARY KEY,
    chiller_id  VARCHAR(50) NOT NULL,
    timestamp   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Pressure sensors (bar)
    suction_pressure    FLOAT NOT NULL,
    discharge_pressure  FLOAT NOT NULL,
    oil_pressure        FLOAT NOT NULL,
    
    -- Temperature sensors (°C)
    suction_temp            FLOAT NOT NULL,
    discharge_temp          FLOAT NOT NULL,
    cooling_water_in_temp   FLOAT NOT NULL,
    cooling_water_out_temp  FLOAT NOT NULL,
    
    -- Electrical
    compressor_current  FLOAT NOT NULL,
    
    -- ML output
    anomaly_score   FLOAT,
    is_anomaly      BOOLEAN DEFAULT FALSE,
    fault_type      VARCHAR(50)
);

-- Index for time-range queries (most common access pattern)
CREATE INDEX idx_sensor_readings_chiller_time 
    ON sensor_readings (chiller_id, timestamp DESC);

-- V2 Migration: Enable TimescaleDB
-- CREATE EXTENSION IF NOT EXISTS timescaledb;
-- SELECT create_hypertable('sensor_readings', 'timestamp');
-- SELECT add_compression_policy('sensor_readings', INTERVAL '7 days');
```

## Consequences

The V1 schema is designed to be TimescaleDB-compatible. The `timestamp` column is the natural partition key. The V2 migration is a two-command operation that does not require application changes.

At V1 volumes (< 1,000 readings/min), PostgreSQL query performance on the indexed `sensor_readings` table will be well within acceptable bounds for dashboard queries (< 100ms for last 1,000 readings).
