"""
ARIA V2 — Prometheus Metrics Instrumentation

Exposes system and business metrics via /metrics endpoint for Prometheus scraping.

Metric categories:
  1. API metrics: request count, latency, error rate
  2. ML metrics: inference latency, anomaly rate, model version
  3. Business metrics: active chillers, critical alerts, TTF estimates
  4. System metrics: DB pool size, model load status

Grafana dashboards consume these metrics for operational visibility.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Generator

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    REGISTRY,
)

# ── API Metrics ───────────────────────────────────────────────────────────────

http_requests_total = Counter(
    "aria_http_requests_total",
    "Total HTTP requests processed",
    ["method", "endpoint", "status_code"],
)

http_request_duration_seconds = Histogram(
    "aria_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

http_requests_in_progress = Gauge(
    "aria_http_requests_in_progress",
    "Number of HTTP requests currently being processed",
    ["method", "endpoint"],
)

# ── ML Inference Metrics ──────────────────────────────────────────────────────

ml_inference_duration_seconds = Histogram(
    "aria_ml_inference_duration_seconds",
    "ML model inference duration in seconds",
    ["model_name", "model_version"],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5],
)

ml_anomaly_score = Histogram(
    "aria_ml_anomaly_score",
    "Distribution of anomaly scores from the inference service",
    ["chiller_id"],
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
)

ml_anomalies_detected_total = Counter(
    "aria_ml_anomalies_detected_total",
    "Total anomalies detected by the ML model",
    ["chiller_id", "alert_level", "fault_type"],
)

ml_predictions_total = Counter(
    "aria_ml_predictions_total",
    "Total predictions made by the ML model",
    ["chiller_id", "model_version"],
)

ml_model_loaded = Gauge(
    "aria_ml_model_loaded",
    "Whether the ML model is currently loaded (1=loaded, 0=not loaded)",
    ["model_name"],
)

# ── Business / Operational Metrics ───────────────────────────────────────────

operational_chillers_total = Gauge(
    "aria_operational_chillers_total",
    "Number of chillers currently reporting data",
)

chiller_alert_level = Gauge(
    "aria_chiller_alert_level",
    "Current alert level per chiller (0=normal, 1=warning, 2=high, 3=critical)",
    ["chiller_id"],
)

chiller_anomaly_rate = Gauge(
    "aria_chiller_anomaly_rate_pct",
    "Anomaly rate percentage for each chiller (last 24h)",
    ["chiller_id"],
)

sensor_readings_ingested_total = Counter(
    "aria_sensor_readings_ingested_total",
    "Total sensor readings ingested",
    ["chiller_id"],
)

forecast_ttf_hours = Gauge(
    "aria_forecast_ttf_hours",
    "Estimated Time-to-Failure in hours (per chiller and sensor)",
    ["chiller_id", "sensor_name"],
)

# ── Drift Monitoring Metrics ──────────────────────────────────────────────────

drift_score = Gauge(
    "aria_drift_score",
    "Current data drift score (fraction of features drifted)",
    ["chiller_id"],
)

drift_detected = Gauge(
    "aria_drift_detected",
    "Whether data drift is currently detected (1=yes, 0=no)",
    ["chiller_id"],
)

drift_reports_total = Counter(
    "aria_drift_reports_total",
    "Total drift reports computed",
    ["chiller_id", "alert_level"],
)

# ── System Metrics ────────────────────────────────────────────────────────────

db_pool_size = Gauge(
    "aria_db_pool_size",
    "Current database connection pool size",
)

db_pool_checked_out = Gauge(
    "aria_db_pool_checked_out",
    "Number of database connections currently checked out",
)

aria_info = Info(
    "aria",
    "ARIA system information",
)


# ── Context Managers ──────────────────────────────────────────────────────────

@contextmanager
def track_inference_time(
    model_name: str = "isolation_forest",
    model_version: str = "v2",
) -> Generator[None, None, None]:
    """Context manager to track ML inference duration."""
    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        ml_inference_duration_seconds.labels(
            model_name=model_name,
            model_version=model_version,
        ).observe(duration)


@contextmanager
def track_request_time(method: str, endpoint: str) -> Generator[None, None, None]:
    """Context manager to track HTTP request duration."""
    http_requests_in_progress.labels(method=method, endpoint=endpoint).inc()
    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        http_request_duration_seconds.labels(
            method=method,
            endpoint=endpoint,
        ).observe(duration)
        http_requests_in_progress.labels(method=method, endpoint=endpoint).dec()


# ── Helper Functions ──────────────────────────────────────────────────────────

def record_prediction(
    chiller_id: str,
    anomaly_score_value: float,
    is_anomaly: bool,
    alert_level: str,
    fault_type: str | None,
    model_version: str = "v2",
) -> None:
    """Record a prediction event across all relevant metrics."""
    ml_predictions_total.labels(
        chiller_id=chiller_id,
        model_version=model_version,
    ).inc()

    ml_anomaly_score.labels(chiller_id=chiller_id).observe(anomaly_score_value)
    sensor_readings_ingested_total.labels(chiller_id=chiller_id).inc()

    if is_anomaly:
        ml_anomalies_detected_total.labels(
            chiller_id=chiller_id,
            alert_level=alert_level,
            fault_type=fault_type or "unknown",
        ).inc()

    # Update alert level gauge
    level_map = {"normal": 0, "warning": 1, "high": 2, "critical": 3}
    chiller_alert_level.labels(chiller_id=chiller_id).set(
        level_map.get(alert_level, 0)
    )


def update_drift_metrics(
    chiller_id: str,
    drift_score_value: float,
    drift_detected_value: bool,
    alert_level: str,
) -> None:
    """Update drift monitoring gauges."""
    cid = chiller_id or "fleet"
    drift_score.labels(chiller_id=cid).set(drift_score_value)
    drift_detected.labels(chiller_id=cid).set(1 if drift_detected_value else 0)
    drift_reports_total.labels(chiller_id=cid, alert_level=alert_level).inc()


def update_ttf_metric(
    chiller_id: str,
    sensor_name: str,
    ttf_hours_value: float | None,
) -> None:
    """Update Time-to-Failure gauge. Uses -1 when no breach predicted."""
    forecast_ttf_hours.labels(
        chiller_id=chiller_id,
        sensor_name=sensor_name,
    ).set(ttf_hours_value if ttf_hours_value is not None else -1.0)


def initialize_metrics(version: str = "2.0.0") -> None:
    """Set static system info metrics at startup."""
    aria_info.info({
        "version":     version,
        "environment": "production",
        "model_type":  "isolation_forest",
    })
    ml_model_loaded.labels(model_name="isolation_forest").set(0)
    ml_model_loaded.labels(model_name="prophet").set(0)
