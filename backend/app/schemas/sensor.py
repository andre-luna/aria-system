"""
ARIA Pydantic Schemas

Request/response models with strict validation.
All sensor values are validated against physically plausible ranges
for NH₃ refrigeration systems.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Sensor Reading Schemas
# ---------------------------------------------------------------------------

class SensorReadingCreate(BaseModel):
    """
    Schema for ingesting a new sensor reading.
    
    All sensor values are validated against physically plausible ranges
    for a 500 TR NH₃ centrifugal chiller.
    """
    chiller_id: str = Field(..., min_length=1, max_length=50, description="Chiller identifier")
    timestamp: Optional[datetime] = Field(None, description="Reading timestamp (UTC). Defaults to now.")

    # Pressure sensors (bar)
    suction_pressure: float = Field(..., ge=0.1, le=10.0, description="Suction pressure (bar)")
    discharge_pressure: float = Field(..., ge=1.0, le=30.0, description="Discharge pressure (bar)")
    oil_pressure: float = Field(..., ge=0.0, le=10.0, description="Oil pressure (bar)")

    # Temperature sensors (°C)
    suction_temp: float = Field(..., ge=-40.0, le=50.0, description="Suction temperature (°C)")
    discharge_temp: float = Field(..., ge=20.0, le=150.0, description="Discharge temperature (°C)")
    cooling_water_in_temp: float = Field(..., ge=5.0, le=50.0, description="Cooling water inlet temperature (°C)")
    cooling_water_out_temp: float = Field(..., ge=5.0, le=70.0, description="Cooling water outlet temperature (°C)")

    # Electrical
    compressor_current: float = Field(..., ge=0.0, le=500.0, description="Compressor motor current (A)")

    @field_validator("chiller_id")
    @classmethod
    def validate_chiller_id(cls, v: str) -> str:
        return v.strip().upper()

    @model_validator(mode="after")
    def validate_thermodynamic_consistency(self) -> "SensorReadingCreate":
        """
        Validate basic thermodynamic consistency.
        Discharge pressure must be higher than suction pressure.
        """
        if self.discharge_pressure <= self.suction_pressure:
            raise ValueError(
                f"Discharge pressure ({self.discharge_pressure} bar) must be greater than "
                f"suction pressure ({self.suction_pressure} bar)"
            )
        if self.cooling_water_out_temp <= self.cooling_water_in_temp:
            raise ValueError(
                "Cooling water outlet temperature must be greater than inlet temperature"
            )
        return self

    class Config:
        json_schema_extra = {
            "example": {
                "chiller_id": "CHILLER-001",
                "suction_pressure": 2.6,
                "discharge_pressure": 13.2,
                "oil_pressure": 3.5,
                "suction_temp": -3.2,
                "discharge_temp": 81.5,
                "cooling_water_in_temp": 26.0,
                "cooling_water_out_temp": 40.5,
                "compressor_current": 98.3,
            }
        }


class SensorReadingResponse(BaseModel):
    """Response schema for a stored sensor reading with ML inference results."""
    id: int
    chiller_id: str
    timestamp: datetime

    # Sensor values
    suction_pressure: float
    discharge_pressure: float
    oil_pressure: float
    suction_temp: float
    discharge_temp: float
    cooling_water_in_temp: float
    cooling_water_out_temp: float
    compressor_current: float

    # ML inference results
    anomaly_score: Optional[float] = None
    is_anomaly: bool = False
    fault_type: Optional[str] = None
    inference_latency_ms: Optional[float] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Prediction Schemas
# ---------------------------------------------------------------------------

class PredictionRequest(BaseModel):
    """Schema for a standalone prediction request (without storing to DB)."""
    chiller_id: str = Field(..., min_length=1, max_length=50)
    suction_pressure: float = Field(..., ge=0.1, le=10.0)
    discharge_pressure: float = Field(..., ge=1.0, le=30.0)
    oil_pressure: float = Field(..., ge=0.0, le=10.0)
    suction_temp: float = Field(..., ge=-40.0, le=50.0)
    discharge_temp: float = Field(..., ge=20.0, le=150.0)
    cooling_water_in_temp: float = Field(..., ge=5.0, le=50.0)
    cooling_water_out_temp: float = Field(..., ge=5.0, le=70.0)
    compressor_current: float = Field(..., ge=0.0, le=500.0)


class PredictionResponse(BaseModel):
    """Schema for anomaly prediction response."""
    chiller_id: str
    anomaly_score: float = Field(..., ge=0.0, le=1.0, description="Normalized anomaly score (0=normal, 1=critical)")
    is_anomaly: bool = Field(..., description="True if anomaly_score exceeds threshold")
    confidence: str = Field(..., description="Confidence level: 'low', 'medium', 'high'")
    fault_type: Optional[str] = Field(None, description="Suspected fault type if anomaly detected")
    alert_level: str = Field(..., description="Alert level: 'normal', 'warning', 'critical'")
    inference_latency_ms: float = Field(..., description="Model inference latency in milliseconds")
    model_version: str = Field(default="v1", description="Model version used for inference")

    class Config:
        json_schema_extra = {
            "example": {
                "chiller_id": "CHILLER-001",
                "anomaly_score": 0.82,
                "is_anomaly": True,
                "confidence": "high",
                "fault_type": "condenser_fouling",
                "alert_level": "critical",
                "inference_latency_ms": 12.4,
                "model_version": "v1",
            }
        }


# ---------------------------------------------------------------------------
# Ingest Response (stores + predicts)
# ---------------------------------------------------------------------------

class IngestResponse(BaseModel):
    """Response for the /ingest endpoint (stores reading and runs inference)."""
    reading_id: int
    chiller_id: str
    timestamp: datetime
    anomaly_score: float
    is_anomaly: bool
    alert_level: str
    fault_type: Optional[str] = None
    inference_latency_ms: float
    message: str


# ---------------------------------------------------------------------------
# Dashboard / Analytics Schemas
# ---------------------------------------------------------------------------

class ChillerStatus(BaseModel):
    """Current status summary for a chiller."""
    chiller_id: str
    chiller_name: str
    is_online: bool
    last_reading_at: Optional[datetime]
    current_anomaly_score: Optional[float]
    is_anomaly: bool
    alert_level: str
    active_fault_type: Optional[str]
    readings_last_hour: int
    anomalies_last_hour: int


class TimeSeriesPoint(BaseModel):
    """A single data point in a time series."""
    timestamp: datetime
    value: float
    is_anomaly: bool = False


class SensorTimeSeries(BaseModel):
    """Time series data for a specific sensor."""
    chiller_id: str
    sensor_name: str
    unit: str
    data: list[TimeSeriesPoint]


class DashboardSummary(BaseModel):
    """Summary data for the main dashboard."""
    total_chillers: int
    online_chillers: int
    active_anomalies: int
    anomaly_rate_last_hour: float
    total_readings_today: int
    chillers: list[ChillerStatus]


# ---------------------------------------------------------------------------
# Health Check Schema
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    """API health check response."""
    status: str
    version: str
    environment: str
    database_connected: bool
    model_loaded: bool
    uptime_seconds: float
