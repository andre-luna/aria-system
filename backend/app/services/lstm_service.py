"""
ARIA V3 — LSTM Forecasting Inference Service
=============================================
Loads the trained bidirectional LSTM model and serves multivariate
time-series forecasts via the FastAPI backend.

The service maintains a rolling buffer of recent sensor readings per chiller
and produces H=12 step-ahead forecasts on demand.
"""

import json
import logging
import os
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional

import joblib
import numpy as np
import torch

logger = logging.getLogger(__name__)

MODEL_DIR = Path(os.getenv("MODEL_DIR", "ml/models"))
LSTM_MODEL_PATH = MODEL_DIR / "lstm_forecaster_v3.pt"
LSTM_SCALER_PATH = MODEL_DIR / "lstm_scaler_v3.pkl"
LSTM_CONFIG_PATH = MODEL_DIR / "lstm_config_v3.json"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


class LSTMInferenceService:
    """
    Singleton service that loads the LSTM model once and serves forecasts.

    Maintains a per-chiller rolling buffer (deque) of the last `seq_len`
    normalised sensor readings, enabling stateful incremental inference.
    """

    def __init__(self):
        self._model = None
        self._scaler = None
        self._config: dict = {}
        self._buffers: Dict[str, deque] = {}
        self._loaded = False

    def load(self) -> bool:
        """Load model, scaler and config from disk. Returns True on success."""
        if not LSTM_MODEL_PATH.exists():
            logger.warning(
                f"LSTM model not found at {LSTM_MODEL_PATH}. "
                "Run train_lstm_forecaster.py first."
            )
            return False

        try:
            self._config = json.loads(LSTM_CONFIG_PATH.read_text())
            self._scaler = joblib.load(LSTM_SCALER_PATH)

            # Lazy import to avoid circular dependency
            from ml.training.train_lstm_forecaster import ChillerLSTMForecaster

            self._model = ChillerLSTMForecaster(
                n_features=self._config["n_features"],
                hidden_size=self._config["hidden_size"],
                num_layers=self._config["num_layers"],
                forecast_horizon=self._config["forecast_horizon"],
                dropout=0.0,  # Disable dropout at inference time
            ).to(DEVICE)

            self._model.load_state_dict(
                torch.load(LSTM_MODEL_PATH, map_location=DEVICE)
            )
            self._model.eval()
            self._loaded = True
            logger.info(
                f"LSTM model loaded: horizon={self._config['forecast_horizon']} steps, "
                f"seq_len={self._config['seq_len']}, device={DEVICE}"
            )
            return True

        except Exception as exc:
            logger.error(f"Failed to load LSTM model: {exc}")
            return False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def update_buffer(self, chiller_id: str, reading: dict) -> None:
        """Append a new sensor reading to the chiller's rolling buffer."""
        if not self._loaded:
            return

        seq_len = self._config.get("seq_len", 48)
        if chiller_id not in self._buffers:
            self._buffers[chiller_id] = deque(maxlen=seq_len)

        feature_cols = self._config.get("feature_cols", [])
        row = [float(reading.get(col, 0.0) or 0.0) for col in feature_cols]
        # Normalise using the fitted scaler
        row_scaled = self._scaler.transform([row])[0]
        self._buffers[chiller_id].append(row_scaled)

    def forecast(self, chiller_id: str) -> Optional[dict]:
        """
        Generate a multi-step forecast for a chiller.

        Returns a dict with:
          - steps: list of H forecast dicts (one per future timestep)
          - horizon: number of steps ahead
          - feature_cols: list of feature names
          - buffer_size: current buffer length
        """
        if not self._loaded:
            return None

        buffer = self._buffers.get(chiller_id)
        seq_len = self._config.get("seq_len", 48)

        if buffer is None or len(buffer) < seq_len:
            logger.debug(
                f"Insufficient buffer for {chiller_id}: "
                f"{len(buffer) if buffer else 0}/{seq_len} steps"
            )
            return None

        # Build input tensor
        x = np.array(list(buffer), dtype=np.float32)  # (seq_len, n_features)
        x_tensor = torch.tensor(x).unsqueeze(0).to(DEVICE)  # (1, seq_len, n_features)

        with torch.no_grad():
            pred_scaled = self._model(x_tensor)  # (1, horizon, n_features)

        pred_scaled_np = pred_scaled.squeeze(0).cpu().numpy()  # (horizon, n_features)
        pred_original = self._scaler.inverse_transform(pred_scaled_np)  # (horizon, n_features)

        feature_cols = self._config.get("feature_cols", [])
        steps = [
            {col: float(pred_original[t, i]) for i, col in enumerate(feature_cols)}
            for t in range(pred_original.shape[0])
        ]

        return {
            "chiller_id": chiller_id,
            "horizon": self._config.get("forecast_horizon", 12),
            "feature_cols": feature_cols,
            "steps": steps,
            "buffer_size": len(buffer),
            "model_version": "lstm_v3",
        }

    def forecast_from_history(self, history: List[dict]) -> Optional[dict]:
        """
        Generate a forecast from an explicit list of historical readings.
        Useful for the REST API endpoint where no buffer state is maintained.
        """
        if not self._loaded:
            return None

        seq_len = self._config.get("seq_len", 48)
        feature_cols = self._config.get("feature_cols", [])

        if len(history) < seq_len:
            return None

        # Take the last seq_len readings
        recent = history[-seq_len:]
        rows = [[float(r.get(col, 0.0) or 0.0) for col in feature_cols] for r in recent]
        rows_scaled = self._scaler.transform(rows)

        x_tensor = torch.tensor(
            np.array(rows_scaled, dtype=np.float32)
        ).unsqueeze(0).to(DEVICE)

        with torch.no_grad():
            pred_scaled = self._model(x_tensor)

        pred_original = self._scaler.inverse_transform(
            pred_scaled.squeeze(0).cpu().numpy()
        )

        steps = [
            {col: float(pred_original[t, i]) for i, col in enumerate(feature_cols)}
            for t in range(pred_original.shape[0])
        ]

        return {
            "horizon": self._config.get("forecast_horizon", 12),
            "feature_cols": feature_cols,
            "steps": steps,
            "model_version": "lstm_v3",
        }


# ── Singleton ─────────────────────────────────────────────────────────────────

_lstm_service: Optional[LSTMInferenceService] = None


def get_lstm_service() -> LSTMInferenceService:
    global _lstm_service
    if _lstm_service is None:
        _lstm_service = LSTMInferenceService()
        _lstm_service.load()
    return _lstm_service
