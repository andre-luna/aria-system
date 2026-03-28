"""
ARIA V2 — Forecast Service

Loads trained Prophet models and serves real-time forecasts via the API.
Caches forecasts to avoid re-running the model on every request.
"""

from __future__ import annotations

import json
import os
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.logging import get_logger

logger = get_logger(__name__)

# Sensors available for forecasting in V2
FORECASTABLE_SENSORS = [
    "discharge_pressure",
    "suction_pressure",
    "discharge_temp",
    "compressor_current",
    "cooling_water_out_temp",
]

# Engineering thresholds for TTF estimation (NH3 chiller domain knowledge)
SENSOR_THRESHOLDS = {
    "discharge_pressure":     {"warning": 15.0, "critical": 17.0, "unit": "bar"},
    "suction_pressure":       {"warning": 1.8,  "critical": 1.5,  "unit": "bar",   "inverted": True},
    "discharge_temp":         {"warning": 90.0, "critical": 95.0, "unit": "°C"},
    "compressor_current":     {"warning": 115.0, "critical": 125.0, "unit": "A"},
    "cooling_water_out_temp": {"warning": 46.0, "critical": 50.0, "unit": "°C"},
}


class ForecastService:
    """
    Serves time-series forecasts from pre-trained Prophet models.

    Models are loaded lazily on first request and cached in memory.
    Each model is keyed by (chiller_id, sensor_name).
    """

    def __init__(self, models_dir: str = "ml/models"):
        self._models_dir = Path(models_dir)
        self._model_cache: dict[str, Any] = {}
        self._loaded_sensors: list[str] = []

    def is_available(self, sensor_name: str) -> bool:
        """Check if a forecast model is available for the given sensor."""
        return self._find_model_path(sensor_name) is not None

    def forecast(
        self,
        sensor_name: str,
        horizon_hours: int = 24,
        chiller_id: str = "CHILLER-001",
    ) -> dict[str, Any]:
        """
        Generate a forecast for the next N hours.

        Returns a dict with:
            - sensor_name: str
            - horizon_hours: int
            - forecast: list of {ds, yhat, yhat_lower, yhat_upper}
            - ttf: Time-to-Failure estimate
            - model_version: str
        """
        model = self._load_model(sensor_name)
        if model is None:
            return {
                "sensor_name": sensor_name,
                "horizon_hours": horizon_hours,
                "forecast": [],
                "ttf": None,
                "model_version": None,
                "error": f"No forecast model available for sensor '{sensor_name}'",
            }

        try:
            # Generate forecast
            periods = int(horizon_hours * 60 / 5)  # 5-minute intervals
            future = model.make_future_dataframe(periods=periods, freq="5min")
            forecast_df = model.predict(future)
            future_only = forecast_df.tail(periods)[["ds", "yhat", "yhat_lower", "yhat_upper"]]

            # Serialize forecast to JSON-friendly format
            forecast_list = [
                {
                    "ds":          row["ds"].isoformat(),
                    "yhat":        round(float(row["yhat"]), 3),
                    "yhat_lower":  round(float(row["yhat_lower"]), 3),
                    "yhat_upper":  round(float(row["yhat_upper"]), 3),
                }
                for _, row in future_only.iterrows()
            ]

            # Estimate TTF
            ttf = self._estimate_ttf(future_only, sensor_name)

            return {
                "sensor_name":   sensor_name,
                "chiller_id":    chiller_id,
                "horizon_hours": horizon_hours,
                "generated_at":  datetime.now(timezone.utc).isoformat(),
                "forecast":      forecast_list,
                "ttf":           ttf,
                "model_version": "v2",
                "model_type":    "prophet",
            }

        except Exception as e:
            logger.error(f"Forecast failed for {sensor_name}: {e}")
            return {
                "sensor_name": sensor_name,
                "horizon_hours": horizon_hours,
                "forecast": [],
                "ttf": None,
                "model_version": None,
                "error": str(e),
            }

    def get_available_sensors(self) -> list[str]:
        """Return list of sensors with available forecast models."""
        available = []
        for sensor in FORECASTABLE_SENSORS:
            if self.is_available(sensor):
                available.append(sensor)
        return available

    # ── Private Methods ───────────────────────────────────────────────────────

    def _load_model(self, sensor_name: str) -> Any | None:
        """Load model from cache or disk."""
        if sensor_name in self._model_cache:
            return self._model_cache[sensor_name]

        model_path = self._find_model_path(sensor_name)
        if model_path is None:
            logger.warning(f"No forecast model found for sensor: {sensor_name}")
            return None

        try:
            with open(model_path, "rb") as f:
                model = pickle.load(f)
            self._model_cache[sensor_name] = model
            logger.info(f"Forecast model loaded: {model_path}")
            return model
        except Exception as e:
            logger.error(f"Failed to load forecast model {model_path}: {e}")
            return None

    def _find_model_path(self, sensor_name: str) -> Path | None:
        """Find the latest model file for a given sensor."""
        patterns = [
            f"prophet_{sensor_name}_v*.pkl",
            f"prophet_{sensor_name}.pkl",
        ]
        for pattern in patterns:
            matches = sorted(self._models_dir.glob(pattern), reverse=True)
            if matches:
                return matches[0]
        return None

    def _estimate_ttf(
        self,
        forecast_df: pd.DataFrame,
        sensor_name: str,
    ) -> dict[str, Any] | None:
        """Estimate Time-to-Failure based on threshold crossing."""
        thresholds = SENSOR_THRESHOLDS.get(sensor_name)
        if not thresholds:
            return None

        warning_threshold = thresholds["warning"]
        inverted = thresholds.get("inverted", False)
        now = pd.Timestamp.now(tz="UTC")

        future_df = forecast_df.copy()
        if future_df["ds"].dt.tz is None:
            future_df["ds"] = future_df["ds"].dt.tz_localize("UTC")

        future_df = future_df[future_df["ds"] > now]

        if inverted:
            breach_mask = future_df["yhat"] <= warning_threshold
        else:
            breach_mask = future_df["yhat"] >= warning_threshold

        if not breach_mask.any():
            return {
                "ttf_hours":       None,
                "threshold_value": warning_threshold,
                "threshold_level": "warning",
                "unit":            thresholds.get("unit", ""),
                "breach_time":     None,
                "status":          "safe",
            }

        breach_row = future_df[breach_mask].iloc[0]
        breach_time = breach_row["ds"]
        ttf_hours = (breach_time - now).total_seconds() / 3600

        # Confidence from prediction interval width
        interval_width = breach_row["yhat_upper"] - breach_row["yhat_lower"]
        relative_width = interval_width / (abs(breach_row["yhat"]) + 1e-8)
        confidence = (
            "high"   if relative_width < 0.10 else
            "medium" if relative_width < 0.25 else
            "low"
        )

        return {
            "ttf_hours":       round(ttf_hours, 2),
            "threshold_value": warning_threshold,
            "threshold_level": "warning",
            "unit":            thresholds.get("unit", ""),
            "breach_time":     breach_time.isoformat(),
            "confidence":      confidence,
            "status":          "at_risk" if ttf_hours < 12 else "monitor",
        }


# ── Singleton ─────────────────────────────────────────────────────────────────
_forecast_service: ForecastService | None = None


def get_forecast_service() -> ForecastService:
    global _forecast_service
    if _forecast_service is None:
        models_dir = os.getenv("MODEL_PATH", "ml/models")
        models_dir = str(Path(models_dir).parent)  # Get directory from file path
        _forecast_service = ForecastService(models_dir=models_dir)
    return _forecast_service
