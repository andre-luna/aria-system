"""
ARIA SQLAlchemy ORM Models

Mirrors the schema defined in scripts/init_db.sql.
Designed for TimescaleDB hypertable conversion in V2.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Chiller(Base):
    """Registry of monitored NH₃ chillers."""
    __tablename__ = "chillers"

    id = Column(String(50), primary_key=True)
    name = Column(String(100), nullable=False)
    location = Column(String(200))
    capacity_tr = Column(Float)
    refrigerant = Column(String(20), default="NH3")
    installed_at = Column(DateTime(timezone=True))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    readings = relationship("SensorReading", back_populates="chiller", lazy="dynamic")
    anomaly_events = relationship("AnomalyEvent", back_populates="chiller", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Chiller id={self.id} name={self.name}>"


class SensorReading(Base):
    """
    Time-series sensor readings from NH₃ chillers.
    
    Designed for TimescaleDB hypertable conversion in V2.
    The composite primary key (id, timestamp) is required for TimescaleDB.
    """
    __tablename__ = "sensor_readings"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    chiller_id = Column(String(50), ForeignKey("chillers.id"), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), primary_key=True)

    # Pressure sensors (bar)
    suction_pressure = Column(Float, nullable=False)
    discharge_pressure = Column(Float, nullable=False)
    oil_pressure = Column(Float, nullable=False)

    # Temperature sensors (°C)
    suction_temp = Column(Float, nullable=False)
    discharge_temp = Column(Float, nullable=False)
    cooling_water_in_temp = Column(Float, nullable=False)
    cooling_water_out_temp = Column(Float, nullable=False)

    # Electrical
    compressor_current = Column(Float, nullable=False)

    # ML inference results
    anomaly_score = Column(Float)
    is_anomaly = Column(Boolean, default=False)
    fault_type = Column(String(50))
    inference_latency_ms = Column(Float)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    chiller = relationship("Chiller", back_populates="readings")

    # Indexes (mirrors init_db.sql)
    __table_args__ = (
        Index("idx_sensor_readings_chiller_time", "chiller_id", "timestamp"),
        Index(
            "idx_sensor_readings_anomaly",
            "chiller_id",
            "timestamp",
            postgresql_where=Column("is_anomaly") == True,
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<SensorReading chiller={self.chiller_id} "
            f"ts={self.timestamp} anomaly={self.is_anomaly}>"
        )


class AnomalyEvent(Base):
    """Aggregated anomaly incidents (multiple consecutive anomalous readings)."""
    __tablename__ = "anomaly_events"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.uuid_generate_v4())
    chiller_id = Column(String(50), ForeignKey("chillers.id"), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=False)
    resolved_at = Column(DateTime(timezone=True))
    fault_type = Column(String(50))
    max_severity = Column(Float, default=0.0)
    reading_count = Column(Integer, default=0)
    acknowledged = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    chiller = relationship("Chiller", back_populates="anomaly_events")

    __table_args__ = (
        Index("idx_anomaly_events_chiller", "chiller_id", "started_at"),
    )

    def __repr__(self) -> str:
        return f"<AnomalyEvent chiller={self.chiller_id} fault={self.fault_type}>"


class ModelVersion(Base):
    """Lightweight model registry (MLflow added in V2)."""
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_name = Column(String(100), nullable=False)
    version = Column(String(20), nullable=False)
    model_type = Column(String(50), nullable=False)
    artifact_path = Column(String(500))
    metrics = Column(JSONB)
    parameters = Column(JSONB)
    is_active = Column(Boolean, default=False)
    trained_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self) -> str:
        return f"<ModelVersion {self.model_name} v{self.version} active={self.is_active}>"
