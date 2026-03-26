"""
ARIA Sensor Service

Business logic for sensor data ingestion, retrieval, and analytics.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.sensor import AnomalyEvent, Chiller, SensorReading
from app.schemas.sensor import (
    ChillerStatus,
    DashboardSummary,
    IngestResponse,
    SensorReadingCreate,
    SensorTimeSeries,
    TimeSeriesPoint,
)
from app.services.inference import InferenceService, get_inference_service

logger = get_logger(__name__)


class SensorService:
    """Service for sensor data operations."""

    def __init__(self, db: Session, inference_svc: Optional[InferenceService] = None):
        self.db = db
        self.inference_svc = inference_svc or get_inference_service()

    def ingest_reading(self, data: SensorReadingCreate) -> IngestResponse:
        """
        Ingest a sensor reading, run ML inference, and store the result.
        
        This is the core pipeline: receive → validate → infer → store → return.
        """
        # Ensure chiller exists (auto-create if not found)
        chiller = self.db.query(Chiller).filter(Chiller.id == data.chiller_id).first()
        if not chiller:
            chiller = Chiller(
                id=data.chiller_id,
                name=f"Chiller {data.chiller_id}",
                refrigerant="NH3",
            )
            self.db.add(chiller)
            self.db.flush()
            logger.info(f"Auto-created chiller record: {data.chiller_id}")

        # Run ML inference
        from app.schemas.sensor import PredictionRequest
        prediction_request = PredictionRequest(
            chiller_id=data.chiller_id,
            suction_pressure=data.suction_pressure,
            discharge_pressure=data.discharge_pressure,
            oil_pressure=data.oil_pressure,
            suction_temp=data.suction_temp,
            discharge_temp=data.discharge_temp,
            cooling_water_in_temp=data.cooling_water_in_temp,
            cooling_water_out_temp=data.cooling_water_out_temp,
            compressor_current=data.compressor_current,
        )

        anomaly_score = 0.0
        is_anomaly = False
        fault_type = None
        alert_level = "normal"
        inference_latency_ms = 0.0

        if self.inference_svc.is_loaded:
            try:
                prediction = self.inference_svc.predict(prediction_request)
                anomaly_score = prediction.anomaly_score
                is_anomaly = prediction.is_anomaly
                fault_type = prediction.fault_type
                alert_level = prediction.alert_level
                inference_latency_ms = prediction.inference_latency_ms
            except Exception as e:
                logger.error(f"Inference failed for {data.chiller_id}: {e}")
        else:
            logger.warning("Model not loaded. Storing reading without inference.")

        # Store reading
        timestamp = data.timestamp or datetime.now(timezone.utc)
        reading = SensorReading(
            chiller_id=data.chiller_id,
            timestamp=timestamp,
            suction_pressure=data.suction_pressure,
            discharge_pressure=data.discharge_pressure,
            oil_pressure=data.oil_pressure,
            suction_temp=data.suction_temp,
            discharge_temp=data.discharge_temp,
            cooling_water_in_temp=data.cooling_water_in_temp,
            cooling_water_out_temp=data.cooling_water_out_temp,
            compressor_current=data.compressor_current,
            anomaly_score=anomaly_score,
            is_anomaly=is_anomaly,
            fault_type=fault_type,
            inference_latency_ms=inference_latency_ms,
        )
        self.db.add(reading)
        self.db.commit()
        self.db.refresh(reading)

        # Handle anomaly event tracking
        if is_anomaly:
            self._update_anomaly_event(data.chiller_id, timestamp, fault_type, anomaly_score)

        return IngestResponse(
            reading_id=reading.id,
            chiller_id=reading.chiller_id,
            timestamp=reading.timestamp,
            anomaly_score=anomaly_score,
            is_anomaly=is_anomaly,
            alert_level=alert_level,
            fault_type=fault_type,
            inference_latency_ms=inference_latency_ms,
            message="Reading ingested and analyzed successfully." if self.inference_svc.is_loaded
                    else "Reading stored. Model not loaded — run training script.",
        )

    def _update_anomaly_event(
        self,
        chiller_id: str,
        timestamp: datetime,
        fault_type: Optional[str],
        severity: float,
    ) -> None:
        """Create or update an active anomaly event for the chiller."""
        # Look for an active (unresolved) event within the last 30 minutes
        cutoff = timestamp - timedelta(minutes=30)
        active_event = (
            self.db.query(AnomalyEvent)
            .filter(
                AnomalyEvent.chiller_id == chiller_id,
                AnomalyEvent.resolved_at.is_(None),
                AnomalyEvent.started_at >= cutoff,
            )
            .first()
        )

        if active_event:
            active_event.reading_count += 1
            active_event.max_severity = max(active_event.max_severity or 0.0, severity)
            if fault_type and not active_event.fault_type:
                active_event.fault_type = fault_type
        else:
            new_event = AnomalyEvent(
                chiller_id=chiller_id,
                started_at=timestamp,
                fault_type=fault_type,
                max_severity=severity,
                reading_count=1,
            )
            self.db.add(new_event)

        self.db.commit()

    def get_recent_readings(
        self,
        chiller_id: str,
        limit: int = 100,
        hours: int = 1,
    ) -> list[SensorReading]:
        """Get recent sensor readings for a chiller."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        return (
            self.db.query(SensorReading)
            .filter(
                SensorReading.chiller_id == chiller_id,
                SensorReading.timestamp >= cutoff,
            )
            .order_by(desc(SensorReading.timestamp))
            .limit(limit)
            .all()
        )

    def get_sensor_timeseries(
        self,
        chiller_id: str,
        sensor_name: str,
        hours: int = 6,
    ) -> SensorTimeSeries:
        """Get time series data for a specific sensor."""
        sensor_units = {
            "suction_pressure": "bar",
            "discharge_pressure": "bar",
            "oil_pressure": "bar",
            "suction_temp": "°C",
            "discharge_temp": "°C",
            "cooling_water_in_temp": "°C",
            "cooling_water_out_temp": "°C",
            "compressor_current": "A",
            "anomaly_score": "score",
        }

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        readings = (
            self.db.query(SensorReading)
            .filter(
                SensorReading.chiller_id == chiller_id,
                SensorReading.timestamp >= cutoff,
            )
            .order_by(SensorReading.timestamp)
            .all()
        )

        data_points = []
        for r in readings:
            value = getattr(r, sensor_name, None)
            if value is not None:
                data_points.append(TimeSeriesPoint(
                    timestamp=r.timestamp,
                    value=value,
                    is_anomaly=r.is_anomaly or False,
                ))

        return SensorTimeSeries(
            chiller_id=chiller_id,
            sensor_name=sensor_name,
            unit=sensor_units.get(sensor_name, ""),
            data=data_points,
        )

    def get_dashboard_summary(self) -> DashboardSummary:
        """Get summary data for the main dashboard."""
        now = datetime.now(timezone.utc)
        one_hour_ago = now - timedelta(hours=1)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        chillers = self.db.query(Chiller).all()
        chiller_statuses = []

        for chiller in chillers:
            # Get latest reading
            latest = (
                self.db.query(SensorReading)
                .filter(SensorReading.chiller_id == chiller.id)
                .order_by(desc(SensorReading.timestamp))
                .first()
            )

            # Count readings and anomalies in last hour
            readings_last_hour = (
                self.db.query(func.count(SensorReading.id))
                .filter(
                    SensorReading.chiller_id == chiller.id,
                    SensorReading.timestamp >= one_hour_ago,
                )
                .scalar() or 0
            )

            anomalies_last_hour = (
                self.db.query(func.count(SensorReading.id))
                .filter(
                    SensorReading.chiller_id == chiller.id,
                    SensorReading.timestamp >= one_hour_ago,
                    SensorReading.is_anomaly == True,
                )
                .scalar() or 0
            )

            is_online = latest is not None and (now - latest.timestamp).seconds < 120
            is_anomaly = latest.is_anomaly if latest else False

            if not is_anomaly:
                alert_level = "normal"
            elif latest and latest.anomaly_score and latest.anomaly_score >= 0.75:
                alert_level = "critical"
            else:
                alert_level = "warning"

            chiller_statuses.append(ChillerStatus(
                chiller_id=chiller.id,
                chiller_name=chiller.name,
                is_online=is_online,
                last_reading_at=latest.timestamp if latest else None,
                current_anomaly_score=latest.anomaly_score if latest else None,
                is_anomaly=is_anomaly,
                alert_level=alert_level,
                active_fault_type=latest.fault_type if latest and is_anomaly else None,
                readings_last_hour=readings_last_hour,
                anomalies_last_hour=anomalies_last_hour,
            ))

        total_readings_today = (
            self.db.query(func.count(SensorReading.id))
            .filter(SensorReading.timestamp >= today_start)
            .scalar() or 0
        )

        active_anomalies = sum(1 for c in chiller_statuses if c.is_anomaly)
        total_readings_last_hour = sum(c.readings_last_hour for c in chiller_statuses)
        total_anomalies_last_hour = sum(c.anomalies_last_hour for c in chiller_statuses)
        anomaly_rate = (
            total_anomalies_last_hour / total_readings_last_hour
            if total_readings_last_hour > 0 else 0.0
        )

        return DashboardSummary(
            total_chillers=len(chillers),
            online_chillers=sum(1 for c in chiller_statuses if c.is_online),
            active_anomalies=active_anomalies,
            anomaly_rate_last_hour=round(anomaly_rate, 4),
            total_readings_today=total_readings_today,
            chillers=chiller_statuses,
        )
