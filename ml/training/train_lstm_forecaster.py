"""
ARIA V3 — Multivariate LSTM Forecaster (PyTorch)
=================================================
Trains a bidirectional LSTM to forecast multiple chiller sensor signals
simultaneously, capturing complex multivariate temporal dependencies that
univariate models (Prophet) cannot model.

Architecture:
  - Input:   Sliding window of T=48 timesteps × N=8 features
  - Encoder: 2-layer Bidirectional LSTM (hidden_size=128)
  - Decoder: Linear projection → N future timesteps × N features
  - Output:  H=12 timesteps ahead forecast (configurable)

Training:
  - Loss: Huber loss (robust to outliers in sensor data)
  - Optimizer: AdamW with cosine annealing LR schedule
  - Early stopping: patience=10 epochs
  - Experiment tracking: MLflow

Usage:
  python ml/training/train_lstm_forecaster.py \
    --data-path data/processed/training_data.csv \
    --epochs 100 \
    --seq-len 48 \
    --forecast-horizon 12
"""

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Tuple

import mlflow
import mlflow.pytorch
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from sklearn.preprocessing import MinMaxScaler
import joblib

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT_NAME = "aria-lstm-forecaster"

FEATURE_COLS = [
    "suction_pressure_bar",
    "discharge_pressure_bar",
    "suction_temp_c",
    "discharge_temp_c",
    "compressor_current_a",
    "condenser_water_in_temp_c",
    "condenser_water_out_temp_c",
    "evaporator_water_out_temp_c",
]

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ── Dataset ───────────────────────────────────────────────────────────────────

class ChillerTimeSeriesDataset(Dataset):
    """
    Sliding-window dataset for multivariate time-series forecasting.

    Each sample: (X, y) where
      X.shape = (seq_len, n_features)
      y.shape = (forecast_horizon, n_features)
    """

    def __init__(
        self,
        data: np.ndarray,
        seq_len: int = 48,
        forecast_horizon: int = 12,
    ):
        self.data = torch.tensor(data, dtype=torch.float32)
        self.seq_len = seq_len
        self.horizon = forecast_horizon
        self.n_samples = len(data) - seq_len - forecast_horizon + 1

    def __len__(self) -> int:
        return max(0, self.n_samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        x = self.data[idx: idx + self.seq_len]
        y = self.data[idx + self.seq_len: idx + self.seq_len + self.horizon]
        return x, y


# ── Model ─────────────────────────────────────────────────────────────────────

class ChillerLSTMForecaster(nn.Module):
    """
    Bidirectional LSTM encoder with linear decoder for multivariate forecasting.

    The bidirectional architecture allows the model to capture both forward
    (trend) and backward (seasonal) temporal patterns in the sensor data.
    """

    def __init__(
        self,
        n_features: int,
        hidden_size: int = 128,
        num_layers: int = 2,
        forecast_horizon: int = 12,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.n_features = n_features
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.forecast_horizon = forecast_horizon

        self.lstm = nn.LSTM(
            input_size=n_features,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            bidirectional=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )

        # Bidirectional doubles the output size
        lstm_output_size = hidden_size * 2

        self.attention = nn.MultiheadAttention(
            embed_dim=lstm_output_size,
            num_heads=4,
            dropout=dropout,
            batch_first=True,
        )

        self.decoder = nn.Sequential(
            nn.Linear(lstm_output_size, 256),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(256, forecast_horizon * n_features),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: (batch, seq_len, n_features)
        Returns:
            predictions: (batch, forecast_horizon, n_features)
        """
        lstm_out, _ = self.lstm(x)                        # (B, T, 2*H)
        attn_out, _ = self.attention(lstm_out, lstm_out, lstm_out)  # (B, T, 2*H)

        # Use the last timestep's attended representation
        context = attn_out[:, -1, :]                      # (B, 2*H)

        out = self.decoder(context)                        # (B, horizon * n_features)
        return out.view(-1, self.forecast_horizon, self.n_features)


# ── Training Loop ─────────────────────────────────────────────────────────────

class EarlyStopping:
    def __init__(self, patience: int = 10, min_delta: float = 1e-4):
        self.patience = patience
        self.min_delta = min_delta
        self.best_loss = float("inf")
        self.counter = 0
        self.should_stop = False

    def step(self, val_loss: float) -> bool:
        if val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                self.should_stop = True
        return self.should_stop


def train_epoch(model, loader, optimizer, criterion, device) -> float:
    model.train()
    total_loss = 0.0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        optimizer.zero_grad()
        pred = model(x)
        loss = criterion(pred, y)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()
        total_loss += loss.item()
    return total_loss / len(loader)


def eval_epoch(model, loader, criterion, device) -> float:
    model.eval()
    total_loss = 0.0
    with torch.no_grad():
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            pred = model(x)
            total_loss += criterion(pred, y).item()
    return total_loss / len(loader)


# ── Main Training Function ────────────────────────────────────────────────────

def run_training(args) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    # ── Load and preprocess data ──────────────────────────────────────────────
    logger.info(f"Loading data from {args.data_path}")
    df = pd.read_csv(args.data_path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp").dropna(subset=FEATURE_COLS)

    # Use only normal operating data for training (exclude fault periods)
    if "active_fault" in df.columns:
        df_normal = df[df["active_fault"].isna() | (df["active_fault"] == "none")]
        logger.info(f"Using {len(df_normal):,} normal samples (excluded fault periods)")
    else:
        df_normal = df

    data = df_normal[FEATURE_COLS].values.astype(np.float32)

    # Scale features to [0, 1]
    scaler = MinMaxScaler()
    data_scaled = scaler.fit_transform(data)

    # Train / val split (80/20, no shuffle to preserve temporal order)
    split_idx = int(len(data_scaled) * 0.8)
    train_data = data_scaled[:split_idx]
    val_data = data_scaled[split_idx:]

    train_ds = ChillerTimeSeriesDataset(train_data, args.seq_len, args.forecast_horizon)
    val_ds = ChillerTimeSeriesDataset(val_data, args.seq_len, args.forecast_horizon)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)

    logger.info(
        f"Dataset: {len(train_ds):,} train samples, {len(val_ds):,} val samples | "
        f"seq_len={args.seq_len}, horizon={args.forecast_horizon}, features={len(FEATURE_COLS)}"
    )

    # ── Build model ───────────────────────────────────────────────────────────
    model = ChillerLSTMForecaster(
        n_features=len(FEATURE_COLS),
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
        forecast_horizon=args.forecast_horizon,
        dropout=args.dropout,
    ).to(DEVICE)

    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    logger.info(f"Model: {total_params:,} trainable parameters | device={DEVICE}")

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=args.epochs, eta_min=1e-6
    )
    criterion = nn.HuberLoss(delta=0.5)
    early_stopper = EarlyStopping(patience=args.patience)

    # ── MLflow tracking ───────────────────────────────────────────────────────
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    with mlflow.start_run(run_name=f"lstm-h{args.forecast_horizon}-s{args.seq_len}"):
        mlflow.log_params({
            "seq_len": args.seq_len,
            "forecast_horizon": args.forecast_horizon,
            "hidden_size": args.hidden_size,
            "num_layers": args.num_layers,
            "dropout": args.dropout,
            "batch_size": args.batch_size,
            "learning_rate": args.lr,
            "epochs": args.epochs,
            "features": FEATURE_COLS,
            "total_params": total_params,
            "device": str(DEVICE),
        })

        best_val_loss = float("inf")
        best_model_state = None

        for epoch in range(1, args.epochs + 1):
            train_loss = train_epoch(model, train_loader, optimizer, criterion, DEVICE)
            val_loss = eval_epoch(model, val_loader, criterion, DEVICE)
            scheduler.step()

            mlflow.log_metrics(
                {"train_loss": train_loss, "val_loss": val_loss},
                step=epoch,
            )

            if val_loss < best_val_loss:
                best_val_loss = val_loss
                best_model_state = {k: v.clone() for k, v in model.state_dict().items()}

            if epoch % 10 == 0:
                logger.info(
                    f"Epoch {epoch:3d}/{args.epochs} | "
                    f"train_loss={train_loss:.6f} | val_loss={val_loss:.6f} | "
                    f"lr={scheduler.get_last_lr()[0]:.2e}"
                )

            if early_stopper.step(val_loss):
                logger.info(f"Early stopping at epoch {epoch} (patience={args.patience})")
                break

        # ── Save artifacts ────────────────────────────────────────────────────
        model.load_state_dict(best_model_state)

        output_dir = Path(args.model_output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save PyTorch model
        model_path = output_dir / "lstm_forecaster_v3.pt"
        torch.save(model.state_dict(), model_path)

        # Save scaler
        scaler_path = output_dir / "lstm_scaler_v3.pkl"
        joblib.dump(scaler, scaler_path)

        # Save model config
        config = {
            "n_features": len(FEATURE_COLS),
            "feature_cols": FEATURE_COLS,
            "hidden_size": args.hidden_size,
            "num_layers": args.num_layers,
            "forecast_horizon": args.forecast_horizon,
            "seq_len": args.seq_len,
            "dropout": args.dropout,
            "best_val_loss": best_val_loss,
        }
        config_path = output_dir / "lstm_config_v3.json"
        config_path.write_text(json.dumps(config, indent=2))

        # Log to MLflow
        mlflow.log_metric("best_val_loss", best_val_loss)
        mlflow.log_artifact(str(model_path))
        mlflow.log_artifact(str(scaler_path))
        mlflow.log_artifact(str(config_path))
        mlflow.pytorch.log_model(model, "lstm_forecaster")

        logger.info(
            f"Training complete. Best val_loss={best_val_loss:.6f}\n"
            f"Artifacts saved to: {output_dir}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ARIA LSTM Forecaster Training")
    parser.add_argument("--data-path", required=True, help="Path to training CSV")
    parser.add_argument("--model-output-dir", default="ml/models", help="Output directory")
    parser.add_argument("--seq-len", type=int, default=48)
    parser.add_argument("--forecast-horizon", type=int, default=12)
    parser.add_argument("--hidden-size", type=int, default=128)
    parser.add_argument("--num-layers", type=int, default=2)
    parser.add_argument("--dropout", type=float, default=0.2)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--patience", type=int, default=10)
    args = parser.parse_args()
    run_training(args)
