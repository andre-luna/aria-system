# ADR-004: API Framework — FastAPI

**Status:** Accepted  
**Date:** 2026-03-25  
**Author:** André Leardine  

---

## Context

ARIA needs an HTTP API to serve two primary functions:
1. **Data ingestion:** Receive sensor readings from the simulator (and eventually from real SCADA systems).
2. **ML inference:** Accept a sensor reading and return an anomaly score in real-time.

The API must be performant (p95 < 50ms for inference), well-documented (engineers need to integrate against it), and type-safe (sensor data has strict schema requirements).

## Decision

**FastAPI** with Pydantic v2 for request/response validation.

## Rationale

| Framework | Async Support | Auto Docs | Type Safety | ML Ecosystem | Performance |
|---|---|---|---|---|---|
| **FastAPI** | Native (ASGI) | ✅ OpenAPI/Swagger | ✅ Pydantic | ✅ | Very High |
| Flask | Limited (WSGI) | ❌ (manual) | ❌ (manual) | ✅ | Medium |
| Django REST | Limited (WSGI) | Partial | Partial | ✅ | Medium |
| Tornado | Native | ❌ | ❌ | ✅ | High |

**Why FastAPI wins:**

1. **Native async support.** FastAPI is built on Starlette (ASGI). When we add database connection pooling (asyncpg) and async ML inference in V2, the framework is already ready. No migration needed.

2. **Automatic OpenAPI documentation.** Every endpoint is automatically documented at `/docs` (Swagger UI) and `/redoc`. This is not a nice-to-have — it's how other engineers (and future employers reviewing this portfolio) will understand and test the API without reading the code.

3. **Pydantic validation.** Sensor readings have strict schema requirements (suction_pressure must be a float, chiller_id must be a non-empty string). Pydantic enforces this at the boundary, before data reaches the database or the model. Invalid data is rejected with a clear 422 error.

4. **Dependency injection.** FastAPI's `Depends()` system makes it clean to inject database sessions, model instances, and configuration into endpoints without global state.

5. **Performance.** FastAPI consistently benchmarks near the top of Python web frameworks. For our inference endpoint, the bottleneck will be the ML model, not the framework.

## Implementation Pattern

```python
# backend/app/api/v1/endpoints/predict.py

from fastapi import APIRouter, Depends
from app.schemas.sensor import SensorReading, PredictionResponse
from app.services.inference import InferenceService

router = APIRouter()

@router.post("/predict", response_model=PredictionResponse)
async def predict_anomaly(
    reading: SensorReading,
    inference_svc: InferenceService = Depends(get_inference_service)
) -> PredictionResponse:
    """
    Score a sensor reading for anomaly probability.
    
    Returns an anomaly score (0.0–1.0) and a boolean flag.
    Scores > 0.7 indicate a likely anomaly. Scores > 0.9 indicate
    a high-confidence anomaly requiring immediate attention.
    """
    result = await inference_svc.predict(reading)
    return PredictionResponse(
        anomaly_score=result.score,
        is_anomaly=result.is_anomaly,
        fault_type=result.fault_type,
        confidence=result.confidence,
        latency_ms=result.latency_ms
    )
```

## Consequences

FastAPI's dependency injection and Pydantic validation add a small amount of boilerplate compared to Flask. This is an acceptable trade-off for the type safety, documentation, and async readiness it provides.

The API will be versioned under `/api/v1/` from day one. This allows V2 to introduce breaking changes under `/api/v2/` without disrupting existing integrations.
