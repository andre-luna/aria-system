"""
ARIA ML Inference Service

Loads the trained Isolation Forest model and provides real-time anomaly scoring.
Designed to be a singleton loaded at application startup.

Performance target: p95 inference latency < 50ms (see ADR-002)
"""

import json
import os
import pickle
import time
from typing import Optional

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.sensor import PredictionRequest, PredictionResponse

logger = get_logger(__name__)
settings = get_settings()


class InferenceService:
    """
    Singleton service for ML model inference.
    
    Loads model artifacts at startup and provides thread-safe prediction.
    The model is loaded once and kept in memory for fast inference.
    """

    def __init__(self):
        self._model = None
        self._scaler = None
        self._feature_config = None
        self._score_min = None
        self._score_max = None
        self._is_loaded = False

    def load(self) -> None:
        """Load model artifacts from disk. Called once at application startup."""
        logger.info("Loading ML model artifacts...")

        try:
            # Load Isolation Forest model
            model_path = settings.model_path
            if not os.path.exists(model_path):
                logger.warning(
                    f"Model not found at {model_path}. "
                    "Run ml/training/train_anomaly_detector.py to train the model."
                )
                self._is_loaded = False
                return

            with open(model_path, "rb") as f:
                self._model = pickle.load(f)

            # Load StandardScaler
            scaler_path = settings.scaler_path
            if not os.path.exists(scaler_path):
                logger.warning(f"Scaler not found at {scaler_path}.")
                self._is_loaded = False
                return

            with open(scaler_path, "rb") as f:
                self._scaler = pickle.load(f)

            # Load feature configuration
            feature_config_path = settings.feature_config_path
            if not os.path.exists(feature_config_path):
                logger.warning(f"Feature config not found at {feature_config_path}.")
                self._is_loaded = False
                return

            with open(feature_config_path, "r") as f:
                self._feature_config = json.load(f)

            self._is_loaded = True
            logger.info(
                f"Model loaded successfully. "
                f"Features: {len(self._feature_config['all_features'])} | "
                f"Model type: IsolationForest"
            )

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self._is_loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    def _engineer_features(self, raw_features: dict) -> np.ndarray:
        """Apply the same feature engineering used during training."""
        # Base features
        features = {k: raw_features[k] for k in self._feature_config["feature_columns"]}

        # Engineered features
        features["compression_ratio"] = (
            raw_features["discharge_pressure"] /
            max(raw_features["suction_pressure"], 0.1)
        )
        features["temp_delta_discharge_suction"] = (
            raw_features["discharge_temp"] - raw_features["suction_temp"]
        )
        features["cooling_water_temp_rise"] = (
            raw_features["cooling_water_out_temp"] - raw_features["cooling_water_in_temp"]
        )
        features["current_per_bar_discharge"] = (
            raw_features["compressor_current"] /
            max(raw_features["discharge_pressure"], 0.1)
        )

        # Return in the correct feature order
        return np.array([
            features[f] for f in self._feature_config["all_features"]
        ]).reshape(1, -1)

    def _classify_fault_type(self, raw_features: dict, anomaly_score: float) -> Optional[str]:
        """
        Heuristic fault classification based on sensor patterns.
        
        This is a rule-based classifier that uses domain knowledge to identify
        the most likely fault type when an anomaly is detected.
        In V2, this will be replaced by a multi-class classifier trained on labeled data.
        """
        if anomaly_score < settings.anomaly_threshold:
            return None

        sp = raw_features["suction_pressure"]
        dp = raw_features["discharge_pressure"]
        dt = raw_features["discharge_temp"]
        current = raw_features["compressor_current"]
        oil = raw_features["oil_pressure"]
        cw_out = raw_features["cooling_water_out_temp"]
        cw_in = raw_features["cooling_water_in_temp"]

        # Refrigerant leak: low suction pressure + high discharge temp
        if sp < 1.8 and dt > 88.0:
            return "refrigerant_leak"

        # Condenser fouling: high discharge pressure + high cooling water outlet temp
        if dp > 15.5 and cw_out > 44.0:
            return "condenser_fouling"

        # Bearing wear: high current + unstable oil pressure
        if current > 120.0 and oil < 2.5:
            return "bearing_wear"

        # High current without other indicators
        if current > 125.0:
            return "bearing_wear"

        # High discharge pressure alone
        if dp > 16.0:
            return "condenser_fouling"

        return "unknown"

    def predict(self, request: PredictionRequest) -> PredictionResponse:
        """
        Run anomaly detection inference on a sensor reading.
        
        Returns anomaly score, classification, and alert level.
        Raises RuntimeError if model is not loaded.
        """
        if not self._is_loaded:
            raise RuntimeError(
                "Inference model is not loaded. "
                "Run the training script first: python ml/training/train_anomaly_detector.py"
            )

        t0 = time.perf_counter()

        # Prepare features
        raw_features = {
            "suction_pressure": request.suction_pressure,
            "discharge_pressure": request.discharge_pressure,
            "oil_pressure": request.oil_pressure,
            "suction_temp": request.suction_temp,
            "discharge_temp": request.discharge_temp,
            "cooling_water_in_temp": request.cooling_water_in_temp,
            "cooling_water_out_temp": request.cooling_water_out_temp,
            "compressor_current": request.compressor_current,
        }

        X = self._engineer_features(raw_features)
        X_scaled = self._scaler.transform(X)

        # Get raw anomaly score from Isolation Forest
        # score_samples returns negative average path length (lower = more anomalous)
        raw_score = -self._model.score_samples(X_scaled)[0]

        # Normalize score to [0, 1]
        # We use a fixed normalization range based on training data statistics
        # This ensures consistent scores across different inference calls
        normalized_score = float(np.clip(
            (raw_score - 0.3) / (0.8 - 0.3),  # Empirical range from training
            0.0,
            1.0
        ))

        latency_ms = (time.perf_counter() - t0) * 1000

        # Determine anomaly status
        is_anomaly = normalized_score >= settings.anomaly_threshold

        # Determine confidence level
        if normalized_score < 0.3:
            confidence = "low"
        elif normalized_score < 0.6:
            confidence = "medium"
        else:
            confidence = "high"

        # Determine alert level
        if not is_anomaly:
            alert_level = "normal"
        elif normalized_score < settings.high_confidence_threshold:
            alert_level = "warning"
        else:
            alert_level = "critical"

        # Classify fault type
        fault_type = self._classify_fault_type(raw_features, normalized_score)

        logger.debug(
            f"Inference | chiller={request.chiller_id} "
            f"score={normalized_score:.3f} anomaly={is_anomaly} "
            f"fault={fault_type} latency={latency_ms:.2f}ms"
        )

        return PredictionResponse(
            chiller_id=request.chiller_id,
            anomaly_score=round(normalized_score, 4),
            is_anomaly=is_anomaly,
            confidence=confidence,
            fault_type=fault_type,
            alert_level=alert_level,
            inference_latency_ms=round(latency_ms, 3),
            model_version="v1",
        )


# ---------------------------------------------------------------------------
# Singleton instance
# ---------------------------------------------------------------------------

_inference_service: Optional[InferenceService] = None


def get_inference_service() -> InferenceService:
    """FastAPI dependency that returns the singleton inference service."""
    global _inference_service
    if _inference_service is None:
        _inference_service = InferenceService()
        _inference_service.load()
    return _inference_service
