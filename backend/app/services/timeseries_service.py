"""
ARIA V2 — TimescaleDB Time-Series Query Service

Provides optimized queries leveraging TimescaleDB's hypertables,
continuous aggregates, and time_bucket functions for high-performance
dashboard and analytics endpoints.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)


class TimeSeriesService:
    """
    Encapsulates all time-series query logic against TimescaleDB.

    Design principle: use raw SQL via SQLAlchemy `text()` for maximum
    control over TimescaleDB-specific functions (time_bucket, 
    continuous aggregates). ORM queries are used only for simple CRUD.
    """

    # ── Public Query Methods ──────────────────────────────────────────────────

    def get_recent_readings(
        self,
        db: Session,
        chiller_id: str,
        hours: int = 24,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """
        Fetch raw sensor readings for the last N hours.
        Uses the hypertable index for fast retrieval.
        """
        query = text("""
            SELECT
                time,
                chiller_id,
                suction_pressure,
                discharge_pressure,
                oil_pressure,
                suction_temp,
                discharge_temp,
                cooling_water_in_temp,
                cooling_water_out_temp,
                compressor_current,
                compression_ratio,
                anomaly_score,
                is_anomaly,
                alert_level,
                fault_type
            FROM sensor_readings
            WHERE chiller_id = :chiller_id
              AND time >= NOW() - INTERVAL ':hours hours'
            ORDER BY time DESC
            LIMIT :limit
        """)
        result = db.execute(
            query,
            {"chiller_id": chiller_id, "hours": hours, "limit": limit},
        )
        return [dict(row._mapping) for row in result]

    def get_aggregated_timeseries(
        self,
        db: Session,
        chiller_id: str,
        sensor_name: str,
        bucket_interval: str = "5 minutes",
        hours: int = 24,
    ) -> list[dict[str, Any]]:
        """
        Fetch time-bucketed aggregates for a specific sensor.
        Uses continuous aggregates when possible for sub-millisecond queries.
        """
        # Map bucket_interval to the appropriate continuous aggregate view
        view = self._select_aggregate_view(bucket_interval)

        if view and sensor_name in self._AGGREGATABLE_SENSORS:
            col = f"avg_{self._SENSOR_COLUMN_MAP.get(sensor_name, sensor_name)}"
            query = text(f"""
                SELECT
                    bucket AS time,
                    {col} AS value,
                    anomaly_count,
                    reading_count
                FROM {view}
                WHERE chiller_id = :chiller_id
                  AND bucket >= NOW() - INTERVAL ':hours hours'
                ORDER BY bucket ASC
            """)
        else:
            # Fallback: direct time_bucket on hypertable
            query = text(f"""
                SELECT
                    time_bucket(:bucket_interval, time) AS time,
                    AVG({sensor_name}) AS value,
                    SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) AS anomaly_count,
                    COUNT(*) AS reading_count
                FROM sensor_readings
                WHERE chiller_id = :chiller_id
                  AND time >= NOW() - INTERVAL ':hours hours'
                GROUP BY 1
                ORDER BY 1 ASC
            """)

        result = db.execute(
            query,
            {
                "chiller_id": chiller_id,
                "bucket_interval": bucket_interval,
                "hours": hours,
            },
        )
        return [dict(row._mapping) for row in result]

    def get_fleet_health_summary(
        self, db: Session
    ) -> list[dict[str, Any]]:
        """
        Returns a per-chiller health summary for the last 24 hours.
        Used by the dashboard's fleet overview panel.
        """
        query = text("""
            SELECT
                chiller_id,
                COUNT(*)                                            AS total_readings,
                SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END)        AS anomaly_count,
                ROUND(
                    100.0 * SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) / COUNT(*),
                    2
                )                                                   AS anomaly_rate_pct,
                MAX(anomaly_score)                                  AS max_anomaly_score,
                AVG(anomaly_score)                                  AS avg_anomaly_score,
                MAX(CASE
                    WHEN alert_level = 'critical' THEN 3
                    WHEN alert_level = 'high'     THEN 2
                    WHEN alert_level = 'warning'  THEN 1
                    ELSE 0
                END)                                                AS max_alert_level_int,
                MAX(time)                                           AS last_reading_at
            FROM sensor_readings
            WHERE time >= NOW() - INTERVAL '24 hours'
            GROUP BY chiller_id
            ORDER BY max_anomaly_score DESC
        """)
        rows = db.execute(query).fetchall()
        result = []
        for row in rows:
            d = dict(row._mapping)
            # Map integer back to string alert level
            level_map = {0: "normal", 1: "warning", 2: "high", 3: "critical"}
            d["max_alert_level"] = level_map.get(d.pop("max_alert_level_int", 0), "normal")
            result.append(d)
        return result

    def get_anomaly_events_window(
        self,
        db: Session,
        chiller_id: str | None = None,
        hours: int = 48,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        Fetch recent anomaly events, optionally filtered by chiller.
        """
        where_clause = "WHERE is_anomaly = TRUE AND time >= NOW() - INTERVAL ':hours hours'"
        params: dict[str, Any] = {"hours": hours, "limit": limit}

        if chiller_id:
            where_clause += " AND chiller_id = :chiller_id"
            params["chiller_id"] = chiller_id

        query = text(f"""
            SELECT
                time,
                chiller_id,
                anomaly_score,
                alert_level,
                fault_type,
                discharge_pressure,
                suction_pressure,
                compressor_current,
                discharge_temp
            FROM sensor_readings
            {where_clause}
            ORDER BY time DESC
            LIMIT :limit
        """)
        result = db.execute(query, params)
        return [dict(row._mapping) for row in result]

    def get_sensor_statistics(
        self,
        db: Session,
        chiller_id: str,
        days: int = 30,
    ) -> dict[str, Any]:
        """
        Compute descriptive statistics for all sensors over the last N days.
        Used for drift detection baseline and dashboard statistics panel.
        """
        query = text("""
            SELECT
                AVG(suction_pressure)       AS mean_suction_pressure,
                STDDEV(suction_pressure)    AS std_suction_pressure,
                AVG(discharge_pressure)     AS mean_discharge_pressure,
                STDDEV(discharge_pressure)  AS std_discharge_pressure,
                AVG(compressor_current)     AS mean_current,
                STDDEV(compressor_current)  AS std_current,
                AVG(discharge_temp)         AS mean_discharge_temp,
                STDDEV(discharge_temp)      AS std_discharge_temp,
                AVG(compression_ratio)      AS mean_compression_ratio,
                STDDEV(compression_ratio)   AS std_compression_ratio,
                COUNT(*)                    AS total_readings,
                MIN(time)                   AS window_start,
                MAX(time)                   AS window_end
            FROM sensor_readings
            WHERE chiller_id = :chiller_id
              AND time >= NOW() - INTERVAL ':days days'
        """)
        result = db.execute(query, {"chiller_id": chiller_id, "days": days})
        row = result.fetchone()
        return dict(row._mapping) if row else {}

    # ── Private Helpers ───────────────────────────────────────────────────────

    _AGGREGATABLE_SENSORS = {
        "suction_pressure", "discharge_pressure", "oil_pressure",
        "suction_temp", "discharge_temp", "cooling_water_in_temp",
        "cooling_water_out_temp", "compressor_current", "anomaly_score",
    }

    _SENSOR_COLUMN_MAP = {
        "cooling_water_in_temp":  "cw_in_temp",
        "cooling_water_out_temp": "cw_out_temp",
        "compressor_current":     "current",
    }

    def _select_aggregate_view(self, bucket_interval: str) -> str | None:
        """Choose the best continuous aggregate view for the requested interval."""
        interval_minutes = self._parse_interval_to_minutes(bucket_interval)
        if interval_minutes is None:
            return None
        if interval_minutes <= 5:
            return "sensor_readings_5min"
        if interval_minutes <= 60:
            return "sensor_readings_1h"
        return None

    @staticmethod
    def _parse_interval_to_minutes(interval: str) -> int | None:
        """Parse a human-readable interval string to minutes."""
        interval = interval.strip().lower()
        if "minute" in interval or "min" in interval:
            try:
                return int(interval.split()[0])
            except (ValueError, IndexError):
                return None
        if "hour" in interval:
            try:
                return int(interval.split()[0]) * 60
            except (ValueError, IndexError):
                return None
        return None


# ── Singleton ─────────────────────────────────────────────────────────────────
_timeseries_service: TimeSeriesService | None = None


def get_timeseries_service() -> TimeSeriesService:
    global _timeseries_service
    if _timeseries_service is None:
        _timeseries_service = TimeSeriesService()
    return _timeseries_service
