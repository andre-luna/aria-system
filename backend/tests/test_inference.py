"""
Tests for the ARIA ML Inference Service.

Tests the inference pipeline without requiring a trained model
by using a mock model for unit tests.
"""

import pickle
import tempfile
import json
import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.schemas.sensor import PredictionRequest


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def normal_reading() -> PredictionRequest:
    """A typical normal sensor reading from an NH₃ chiller."""
    return PredictionRequest(
        chiller_id="CHILLER-001",
        suction_pressure=2.6,
        discharge_pressure=13.2,
        oil_pressure=3.5,
        suction_temp=-3.2,
        discharge_temp=81.5,
        cooling_water_in_temp=26.0,
        cooling_water_out_temp=40.5,
        compressor_current=98.3,
    )


@pytest.fixture
def anomalous_reading() -> PredictionRequest:
    """A sensor reading indicating condenser fouling."""
    return PredictionRequest(
        chiller_id="CHILLER-001",
        suction_pressure=2.5,
        discharge_pressure=17.8,   # High: condenser fouling
        oil_pressure=3.2,
        suction_temp=-2.0,
        discharge_temp=95.0,        # High: poor heat rejection
        cooling_water_in_temp=26.0,
        cooling_water_out_temp=50.0, # High: heat exchanger fouled
        compressor_current=118.0,   # High: more work to compress
    )


# ── Schema Validation Tests ───────────────────────────────────────────────────

class TestSensorReadingSchema:
    def test_valid_reading_passes(self, normal_reading):
        assert normal_reading.chiller_id == "CHILLER-001"
        assert normal_reading.suction_pressure == 2.6

    def test_chiller_id_stripped_and_uppercased(self):
        from app.schemas.sensor import SensorReadingCreate
        reading = SensorReadingCreate(
            chiller_id="  chiller-001  ",
            suction_pressure=2.6,
            discharge_pressure=13.2,
            oil_pressure=3.5,
            suction_temp=-3.2,
            discharge_temp=81.5,
            cooling_water_in_temp=26.0,
            cooling_water_out_temp=40.5,
            compressor_current=98.3,
        )
        assert reading.chiller_id == "CHILLER-001"

    def test_invalid_pressure_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            PredictionRequest(
                chiller_id="CHILLER-001",
                suction_pressure=-5.0,  # Invalid: negative pressure
                discharge_pressure=13.2,
                oil_pressure=3.5,
                suction_temp=-3.2,
                discharge_temp=81.5,
                cooling_water_in_temp=26.0,
                cooling_water_out_temp=40.5,
                compressor_current=98.3,
            )

    def test_thermodynamic_consistency_validated(self):
        """Discharge pressure must be greater than suction pressure."""
        from pydantic import ValidationError
        from app.schemas.sensor import SensorReadingCreate
        with pytest.raises(ValidationError):
            SensorReadingCreate(
                chiller_id="CHILLER-001",
                suction_pressure=15.0,   # Higher than discharge: invalid
                discharge_pressure=5.0,
                oil_pressure=3.5,
                suction_temp=-3.2,
                discharge_temp=81.5,
                cooling_water_in_temp=26.0,
                cooling_water_out_temp=40.5,
                compressor_current=98.3,
            )


# ── Inference Service Tests ───────────────────────────────────────────────────

class TestInferenceService:
    def test_service_reports_not_loaded_without_model(self):
        from app.services.inference import InferenceService
        svc = InferenceService()
        assert svc.is_loaded is False

    def test_predict_raises_when_not_loaded(self, normal_reading):
        from app.services.inference import InferenceService
        svc = InferenceService()
        with pytest.raises(RuntimeError, match="not loaded"):
            svc.predict(normal_reading)

    def test_fault_classification_condenser_fouling(self, anomalous_reading):
        """High discharge pressure + high cooling water temp → condenser fouling."""
        from app.services.inference import InferenceService
        svc = InferenceService()
        raw = {
            "suction_pressure": anomalous_reading.suction_pressure,
            "discharge_pressure": anomalous_reading.discharge_pressure,
            "oil_pressure": anomalous_reading.oil_pressure,
            "suction_temp": anomalous_reading.suction_temp,
            "discharge_temp": anomalous_reading.discharge_temp,
            "cooling_water_in_temp": anomalous_reading.cooling_water_in_temp,
            "cooling_water_out_temp": anomalous_reading.cooling_water_out_temp,
            "compressor_current": anomalous_reading.compressor_current,
        }
        fault = svc._classify_fault_type(raw, anomaly_score=0.8)
        assert fault == "condenser_fouling"

    def test_fault_classification_normal_returns_none(self, normal_reading):
        from app.services.inference import InferenceService
        svc = InferenceService()
        raw = {
            "suction_pressure": normal_reading.suction_pressure,
            "discharge_pressure": normal_reading.discharge_pressure,
            "oil_pressure": normal_reading.oil_pressure,
            "suction_temp": normal_reading.suction_temp,
            "discharge_temp": normal_reading.discharge_temp,
            "cooling_water_in_temp": normal_reading.cooling_water_in_temp,
            "cooling_water_out_temp": normal_reading.cooling_water_out_temp,
            "compressor_current": normal_reading.compressor_current,
        }
        fault = svc._classify_fault_type(raw, anomaly_score=0.2)
        assert fault is None


# ── Simulator Tests ───────────────────────────────────────────────────────────

class TestChillerSimulator:
    def test_simulator_generates_readings(self):
        import sys
        sys.path.insert(0, ".")
        from data.simulator.chiller_simulator import ChillerSimulator, FaultType

        sim = ChillerSimulator(chiller_id="TEST-001", fault_type=FaultType.NONE)
        reading = sim.generate_reading()

        assert reading.chiller_id == "TEST-001"
        assert reading.suction_pressure > 0
        assert reading.discharge_pressure > reading.suction_pressure
        assert reading.fault_type == "none"
        assert reading.fault_severity == 0.0

    def test_fault_increases_severity_over_time(self):
        import sys
        sys.path.insert(0, ".")
        from data.simulator.chiller_simulator import ChillerSimulator, FaultType

        sim = ChillerSimulator(
            chiller_id="TEST-001",
            fault_type=FaultType.REFRIGERANT_LEAK,
            fault_start_after=0,
            fault_progression_rate=0.1,
            random_seed=42,
        )
        readings = [sim.generate_reading() for _ in range(10)]
        severities = [r.fault_severity for r in readings]

        # Severity should increase monotonically
        assert severities[-1] > severities[0]

    def test_condenser_fouling_raises_discharge_pressure(self):
        import sys
        sys.path.insert(0, ".")
        from data.simulator.chiller_simulator import ChillerSimulator, FaultType

        normal_sim = ChillerSimulator(fault_type=FaultType.NONE, random_seed=42)
        fault_sim = ChillerSimulator(
            fault_type=FaultType.CONDENSER_FOULING,
            fault_start_after=0,
            fault_progression_rate=0.5,  # Fast progression for test
            random_seed=42,
        )

        # Generate many readings to get stable averages
        normal_readings = [normal_sim.generate_reading() for _ in range(50)]
        fault_readings = [fault_sim.generate_reading() for _ in range(50)]

        avg_normal_dp = sum(r.discharge_pressure for r in normal_readings) / 50
        avg_fault_dp = sum(r.discharge_pressure for r in fault_readings) / 50

        # Fouling should increase discharge pressure
        assert avg_fault_dp > avg_normal_dp
