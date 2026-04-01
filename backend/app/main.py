"""
ARIA FastAPI Application

Entry point for the ARIA backend API.
Configures middleware, routers, startup/shutdown events, and health checks.
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.endpoints import router as v1_router
from app.api.v1.endpoints_v3 import router as v3_router
from app.api.v1.endpoints_v4 import router as v4_router
from app.core.config import get_settings
from app.core.database import check_db_connection
from app.core.logging import get_logger
from app.schemas.sensor import HealthResponse
from app.services.inference import get_inference_service

logger = get_logger(__name__)
settings = get_settings()

# Application start time (for uptime calculation)
_start_time = time.time()


# ---------------------------------------------------------------------------
# Application Lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info(f"Starting ARIA API v{settings.app_version} [{settings.environment}]")

    # Pre-load ML model at startup (not on first request)
    inference_svc = get_inference_service()
    if inference_svc.is_loaded:
        logger.info("ML model loaded and ready for inference.")
    else:
        logger.warning(
            "ML model not loaded. API will accept data but inference will be unavailable. "
            "Run: python ml/training/train_anomaly_detector.py"
        )

    # Check database connectivity
    if check_db_connection():
        logger.info("Database connection verified.")
    else:
        logger.error("Database connection failed. Check DATABASE_URL configuration.")

    yield

    # Shutdown
    logger.info("ARIA API shutting down.")


# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="ARIA — Autonomous Reliability & Intelligence Analytics",
    description="""
## ARIA API v1

Real-time anomaly detection and predictive maintenance for industrial NH₃ refrigeration systems.

### Key Capabilities

- **Real-time Anomaly Detection**: Score incoming sensor readings using Isolation Forest
- **Multi-chiller Monitoring**: Monitor multiple NH₃ chillers simultaneously  
- **Fault Classification**: Identify suspected fault types (refrigerant leak, condenser fouling, bearing wear)
- **Time Series Analytics**: Query historical sensor data and anomaly trends
- **Dashboard Summary**: Aggregated status for operational dashboards

### Architecture

This API is the serving layer of the ARIA platform. It receives sensor readings from
the NH₃ chiller simulator (or real SCADA systems), runs ML inference, stores results
in PostgreSQL, and serves data to the React dashboard.

### Documentation

- [Architecture Decision Records](https://github.com/andre-luna/aria-system/tree/main/docs/adr)
- [Setup Guide](https://github.com/andre-luna/aria-system/blob/main/docs/guides/setup.md)
    """,
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

# CORS — allow React dashboard and development tools
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gzip compression for large responses (time series data)
app.add_middleware(GZipMiddleware, minimum_size=1000)


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Health check",
    description="Returns API health status, database connectivity, and model status.",
)
def health_check() -> HealthResponse:
    """API health check endpoint."""
    inference_svc = get_inference_service()
    db_ok = check_db_connection()

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        version=settings.app_version,
        environment=settings.environment,
        database_connected=db_ok,
        model_loaded=inference_svc.is_loaded,
        uptime_seconds=round(time.time() - _start_time, 2),
    )


@app.get("/", include_in_schema=False)
def root():
    """Root redirect to API documentation."""
    return JSONResponse(
        content={
            "name": "ARIA API",
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
        }
    )


# ---------------------------------------------------------------------------
# API Routers
# ---------------------------------------------------------------------------

app.include_router(
    v1_router,
    prefix=settings.api_v1_prefix,
)

# V3 — RAG Copilot + Kafka endpoints
# Note: endpoints_v3 already has prefix='/api/v1' built-in (legacy), included at root
app.include_router(v3_router)

# V4 — Ops Copilot decision-support layer
app.include_router(
    v4_router,
    prefix=settings.api_v1_prefix,
)


# ---------------------------------------------------------------------------
# Development Server
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
