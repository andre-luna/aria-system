"""
ARIA API v1 Endpoints

FastAPI router with all v1 endpoints.
All endpoints are documented via OpenAPI (accessible at /docs).
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.sensor import (
    DashboardSummary,
    IngestResponse,
    PredictionRequest,
    PredictionResponse,
    SensorReadingCreate,
    SensorReadingResponse,
    SensorTimeSeries,
)
from app.services.inference import InferenceService, get_inference_service
from app.services.sensor_service import SensorService

router = APIRouter()


# ---------------------------------------------------------------------------
# Ingestion Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest sensor reading",
    description="""
    Receive a sensor reading from an NH₃ chiller, run real-time anomaly detection,
    store the result in PostgreSQL, and return the inference result.
    
    This is the primary data ingestion endpoint. The sensor simulator calls this
    endpoint at a configurable interval (default: every 5 seconds per chiller).
    
    **Anomaly Score:** 0.0 = perfectly normal, 1.0 = critical anomaly
    **Alert Levels:** normal → warning (score ≥ 0.5) → critical (score ≥ 0.75)
    """,
    tags=["Ingestion"],
)
def ingest_reading(
    data: SensorReadingCreate,
    db: Session = Depends(get_db),
    inference_svc: InferenceService = Depends(get_inference_service),
) -> IngestResponse:
    """Ingest a sensor reading and run anomaly detection."""
    service = SensorService(db=db, inference_svc=inference_svc)
    return service.ingest_reading(data)


# ---------------------------------------------------------------------------
# Prediction Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/predict",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Predict anomaly (without storing)",
    description="""
    Run anomaly detection on a sensor reading without storing it to the database.
    
    Use this endpoint for:
    - Testing the model with specific sensor values
    - Integration with external systems that manage their own storage
    - Real-time alerting without data persistence
    """,
    tags=["Prediction"],
)
def predict_anomaly(
    request: PredictionRequest,
    inference_svc: InferenceService = Depends(get_inference_service),
) -> PredictionResponse:
    """Run anomaly detection without storing the reading."""
    if not inference_svc.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model is not loaded. Run the training script first.",
        )
    return inference_svc.predict(request)


# ---------------------------------------------------------------------------
# Dashboard / Analytics Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/dashboard",
    response_model=DashboardSummary,
    summary="Get dashboard summary",
    description="Returns a summary of all chillers' current status for the main dashboard.",
    tags=["Dashboard"],
)
def get_dashboard(
    db: Session = Depends(get_db),
    inference_svc: InferenceService = Depends(get_inference_service),
) -> DashboardSummary:
    """Get dashboard summary with all chillers' status."""
    service = SensorService(db=db, inference_svc=inference_svc)
    return service.get_dashboard_summary()


@router.get(
    "/chillers/{chiller_id}/readings",
    response_model=list[SensorReadingResponse],
    summary="Get recent readings for a chiller",
    tags=["Readings"],
)
def get_recent_readings(
    chiller_id: str,
    limit: int = Query(default=100, ge=1, le=1000, description="Number of readings to return"),
    hours: int = Query(default=1, ge=1, le=168, description="Time window in hours"),
    db: Session = Depends(get_db),
    inference_svc: InferenceService = Depends(get_inference_service),
) -> list[SensorReadingResponse]:
    """Get recent sensor readings for a specific chiller."""
    service = SensorService(db=db, inference_svc=inference_svc)
    readings = service.get_recent_readings(chiller_id=chiller_id, limit=limit, hours=hours)
    return [SensorReadingResponse.model_validate(r) for r in readings]


@router.get(
    "/chillers/{chiller_id}/timeseries/{sensor_name}",
    response_model=SensorTimeSeries,
    summary="Get sensor time series",
    description="""
    Get time series data for a specific sensor on a chiller.
    
    **Available sensors:**
    - `suction_pressure` (bar)
    - `discharge_pressure` (bar)
    - `oil_pressure` (bar)
    - `suction_temp` (°C)
    - `discharge_temp` (°C)
    - `cooling_water_in_temp` (°C)
    - `cooling_water_out_temp` (°C)
    - `compressor_current` (A)
    - `anomaly_score` (0.0–1.0)
    """,
    tags=["Analytics"],
)
def get_sensor_timeseries(
    chiller_id: str,
    sensor_name: str,
    hours: int = Query(default=6, ge=1, le=168, description="Time window in hours"),
    db: Session = Depends(get_db),
    inference_svc: InferenceService = Depends(get_inference_service),
) -> SensorTimeSeries:
    """Get time series data for a specific sensor."""
    valid_sensors = [
        "suction_pressure", "discharge_pressure", "oil_pressure",
        "suction_temp", "discharge_temp", "cooling_water_in_temp",
        "cooling_water_out_temp", "compressor_current", "anomaly_score",
    ]
    if sensor_name not in valid_sensors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid sensor name. Valid options: {valid_sensors}",
        )

    service = SensorService(db=db, inference_svc=inference_svc)
    return service.get_sensor_timeseries(chiller_id=chiller_id, sensor_name=sensor_name, hours=hours)
