"""
Integration tests for the ARIA FastAPI endpoints.

Uses TestClient to test the full request/response cycle.
Database interactions are mocked to keep tests fast and isolated.
"""

from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import pytest


@pytest.fixture
def mock_db():
    """Mock database session."""
    return MagicMock()


@pytest.fixture
def mock_inference_not_loaded():
    """Mock inference service with model not loaded."""
    svc = MagicMock()
    svc.is_loaded = False
    return svc


@pytest.fixture
def mock_inference_loaded():
    """Mock inference service with model loaded and returning normal prediction."""
    from app.schemas.sensor import PredictionResponse
    svc = MagicMock()
    svc.is_loaded = True
    svc.predict.return_value = PredictionResponse(
        chiller_id="CHILLER-001",
        anomaly_score=0.12,
        is_anomaly=False,
        confidence="low",
        fault_type=None,
        alert_level="normal",
        inference_latency_ms=8.5,
        model_version="v1",
    )
    return svc


@pytest.fixture
def client(mock_db, mock_inference_loaded):
    """FastAPI test client with mocked dependencies."""
    from app.main import app
    from app.core.database import get_db
    from app.services.inference import get_inference_service

    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_inference_service] = lambda: mock_inference_loaded

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# ── Health Check ──────────────────────────────────────────────────────────────

class TestHealthCheck:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_schema(self, client):
        data = client.get("/health").json()
        assert "status" in data
        assert "version" in data
        assert "database_connected" in data
        assert "model_loaded" in data
        assert "uptime_seconds" in data

    def test_root_returns_api_info(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert data["docs"] == "/docs"


# ── Prediction Endpoint ───────────────────────────────────────────────────────

class TestPredictEndpoint:
    VALID_PAYLOAD = {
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

    def test_predict_returns_200(self, client):
        response = client.post("/api/v1/predict", json=self.VALID_PAYLOAD)
        assert response.status_code == 200

    def test_predict_response_has_required_fields(self, client):
        data = client.post("/api/v1/predict", json=self.VALID_PAYLOAD).json()
        assert "anomaly_score" in data
        assert "is_anomaly" in data
        assert "alert_level" in data
        assert "inference_latency_ms" in data
        assert "model_version" in data

    def test_predict_score_in_valid_range(self, client):
        data = client.post("/api/v1/predict", json=self.VALID_PAYLOAD).json()
        assert 0.0 <= data["anomaly_score"] <= 1.0

    def test_predict_invalid_payload_returns_422(self, client):
        """Missing required fields should return 422 Unprocessable Entity."""
        response = client.post("/api/v1/predict", json={"chiller_id": "CHILLER-001"})
        assert response.status_code == 422

    def test_predict_negative_pressure_rejected(self, client):
        payload = {**self.VALID_PAYLOAD, "suction_pressure": -5.0}
        response = client.post("/api/v1/predict", json=payload)
        assert response.status_code == 422

    def test_predict_503_when_model_not_loaded(self, mock_db, mock_inference_not_loaded):
        from app.main import app
        from app.core.database import get_db
        from app.services.inference import get_inference_service

        app.dependency_overrides[get_db] = lambda: mock_db
        app.dependency_overrides[get_inference_service] = lambda: mock_inference_not_loaded

        with TestClient(app) as c:
            response = c.post("/api/v1/predict", json=self.VALID_PAYLOAD)

        app.dependency_overrides.clear()
        assert response.status_code == 503


# ── Timeseries Endpoint ───────────────────────────────────────────────────────

class TestTimeseriesEndpoint:
    def test_invalid_sensor_name_returns_400(self, client):
        response = client.get("/api/v1/chillers/CHILLER-001/timeseries/invalid_sensor")
        assert response.status_code == 400

    def test_valid_sensor_name_accepted(self, client, mock_db):
        from app.services.sensor_service import SensorService
        from app.schemas.sensor import SensorTimeSeries

        with patch.object(SensorService, "get_sensor_timeseries") as mock_ts:
            mock_ts.return_value = SensorTimeSeries(
                chiller_id="CHILLER-001",
                sensor_name="discharge_pressure",
                unit="bar",
                data=[],
            )
            response = client.get(
                "/api/v1/chillers/CHILLER-001/timeseries/discharge_pressure"
            )
        assert response.status_code == 200
