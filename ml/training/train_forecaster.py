"""
ARIA V2 — Forecasting Pipeline (Prophet + LSTM)

Trains a time-series forecasting model for each sensor of each chiller.
Uses Facebook Prophet as the primary model (V2) with LSTM as a comparison
model tracked via MLflow.

Usage:
    python ml/training/train_forecaster.py \
        --data-path data/processed/training_data.csv \
        --chiller-id CHILLER-001 \
        --sensor discharge_pressure \
        --horizon 24 \
        --model-output ml/models/prophet_discharge_pressure_v1.pkl \
        --mlflow-uri http://localhost:5000

Outputs:
    - Serialized Prophet model (.pkl)
    - Evaluation metrics (MAE, RMSE, MAPE)
    - MLflow experiment run with artifacts
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# ── Sensor thresholds for Time-to-Failure estimation ─────────────────────────
# Based on NH3 chiller operational limits (engineering domain knowledge)
SENSOR_THRESHOLDS = {
    "discharge_pressure":      {"warning": 15.0, "critical": 17.0},
    "suction_pressure":        {"warning": 1.8,  "critical": 1.5},   # low = bad
    "discharge_temp":          {"warning": 90.0, "critical": 95.0},
    "compressor_current":      {"warning": 115.0, "critical": 125.0},
    "cooling_water_out_temp":  {"warning": 46.0, "critical": 50.0},
    "oil_pressure":            {"warning": 2.8,  "critical": 2.5},   # low = bad
}

# Sensors where LOWER values indicate failure (inverted thresholds)
INVERTED_SENSORS = {"suction_pressure", "oil_pressure"}


def load_and_prepare_data(
    data_path: str,
    chiller_id: str,
    sensor_name: str,
    min_rows: int = 500,
) -> pd.DataFrame:
    """Load CSV and prepare Prophet-compatible DataFrame (ds, y)."""
    df = pd.read_csv(data_path, parse_dates=["timestamp_utc"])
    df = df[df["chiller_id"] == chiller_id].copy()

    if len(df) < min_rows:
        raise ValueError(
            f"Insufficient data for {chiller_id}: {len(df)} rows (min {min_rows})"
        )

    if sensor_name not in df.columns:
        raise ValueError(f"Sensor '{sensor_name}' not found in dataset")

    # Prophet requires columns named 'ds' and 'y'
    prophet_df = pd.DataFrame({
        "ds": df["timestamp_utc"],
        "y":  df[sensor_name].astype(float),
    }).dropna().sort_values("ds").reset_index(drop=True)

    # Remove outliers (> 4 sigma) to improve forecast quality
    mean, std = prophet_df["y"].mean(), prophet_df["y"].std()
    prophet_df = prophet_df[
        (prophet_df["y"] >= mean - 4 * std) &
        (prophet_df["y"] <= mean + 4 * std)
    ]

    print(f"  Loaded {len(prophet_df)} rows for {chiller_id}/{sensor_name}")
    return prophet_df


def train_prophet_model(
    df: pd.DataFrame,
    sensor_name: str,
    horizon_hours: int = 24,
    test_fraction: float = 0.15,
) -> tuple[Any, dict[str, float], pd.DataFrame]:
    """
    Train a Prophet model and evaluate on a held-out test set.

    Returns:
        model: Trained Prophet model
        metrics: Dict with MAE, RMSE, MAPE
        forecast_df: Forecast DataFrame for the test period
    """
    try:
        from prophet import Prophet
    except ImportError:
        print("Installing prophet...")
        os.system("pip install prophet --quiet")
        from prophet import Prophet

    # Train/test split
    split_idx = int(len(df) * (1 - test_fraction))
    train_df = df.iloc[:split_idx]
    test_df  = df.iloc[split_idx:]

    # Configure Prophet with domain-specific settings
    model = Prophet(
        changepoint_prior_scale=0.05,       # Conservative: industrial sensors are stable
        seasonality_prior_scale=10.0,
        daily_seasonality=True,
        weekly_seasonality=True,
        yearly_seasonality=False,           # V1 data < 1 year
        interval_width=0.95,                # 95% confidence interval
    )

    # Add hourly seasonality for industrial equipment patterns
    model.add_seasonality(
        name="hourly",
        period=1 / 24,
        fourier_order=5,
    )

    print(f"  Training Prophet on {len(train_df)} rows...")
    model.fit(train_df)

    # Evaluate on test set
    future_test = model.make_future_dataframe(
        periods=len(test_df),
        freq="5min",
        include_history=False,
    )
    forecast_test = model.predict(future_test)

    y_true = test_df["y"].values
    y_pred = forecast_test["yhat"].values[: len(y_true)]

    mae  = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mape = float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-8))) * 100)

    metrics = {
        "mae":          round(mae, 4),
        "rmse":         round(rmse, 4),
        "mape_pct":     round(mape, 4),
        "train_rows":   len(train_df),
        "test_rows":    len(test_df),
        "horizon_hours": horizon_hours,
        "sensor_name":  sensor_name,
    }

    print(f"  Metrics → MAE: {mae:.3f} | RMSE: {rmse:.3f} | MAPE: {mape:.2f}%")
    return model, metrics, forecast_test


def generate_forecast(
    model: Any,
    horizon_hours: int = 24,
    freq: str = "5min",
) -> pd.DataFrame:
    """Generate a forward-looking forecast for the next N hours."""
    periods = int(horizon_hours * 60 / 5)  # 5-minute intervals
    future = model.make_future_dataframe(periods=periods, freq=freq)
    forecast = model.predict(future)
    return forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(periods)


def estimate_time_to_failure(
    forecast_df: pd.DataFrame,
    sensor_name: str,
    threshold_level: str = "warning",
) -> dict[str, Any]:
    """
    Estimate Time-to-Failure (TTF) based on forecast crossing a threshold.

    Returns a dict with:
        - ttf_hours: estimated hours until threshold breach (None if not predicted)
        - threshold_value: the threshold used
        - breach_time: estimated datetime of breach
        - confidence: 'high' | 'medium' | 'low'
    """
    thresholds = SENSOR_THRESHOLDS.get(sensor_name)
    if not thresholds:
        return {"ttf_hours": None, "threshold_value": None, "breach_time": None}

    threshold = thresholds[threshold_level]
    inverted = sensor_name in INVERTED_SENSORS

    now = pd.Timestamp.now(tz="UTC")
    future_df = forecast_df[forecast_df["ds"] > now].copy()

    if inverted:
        breach_mask = future_df["yhat"] <= threshold
    else:
        breach_mask = future_df["yhat"] >= threshold

    if not breach_mask.any():
        return {
            "ttf_hours": None,
            "threshold_value": threshold,
            "breach_time": None,
            "confidence": "high",  # No breach predicted = good
        }

    breach_row = future_df[breach_mask].iloc[0]
    breach_time = breach_row["ds"]

    if breach_time.tzinfo is None:
        breach_time = breach_time.tz_localize("UTC")

    ttf_hours = (breach_time - now).total_seconds() / 3600

    # Confidence based on prediction interval width at breach point
    interval_width = breach_row["yhat_upper"] - breach_row["yhat_lower"]
    relative_width = interval_width / (abs(breach_row["yhat"]) + 1e-8)
    confidence = "high" if relative_width < 0.1 else ("medium" if relative_width < 0.25 else "low")

    return {
        "ttf_hours":       round(ttf_hours, 2),
        "threshold_value": threshold,
        "breach_time":     breach_time.isoformat(),
        "confidence":      confidence,
    }


def log_to_mlflow(
    model: Any,
    metrics: dict[str, float],
    params: dict[str, Any],
    model_output_path: str,
    mlflow_uri: str,
    experiment_name: str = "aria-forecasting",
) -> str | None:
    """Log model, metrics and params to MLflow. Returns run_id."""
    try:
        import mlflow
        import mlflow.sklearn
    except ImportError:
        print("  MLflow not installed, skipping tracking.")
        return None

    mlflow.set_tracking_uri(mlflow_uri)
    mlflow.set_experiment(experiment_name)

    with mlflow.start_run(run_name=f"prophet_{params.get('sensor_name', 'unknown')}") as run:
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        mlflow.log_artifact(model_output_path)

        # Log model with signature
        try:
            import mlflow.pyfunc
            mlflow.log_artifact(model_output_path, artifact_path="model")
        except Exception:
            pass

        run_id = run.info.run_id
        print(f"  MLflow run logged: {run_id}")
        return run_id


def save_model(model: Any, output_path: str) -> None:
    """Serialize the Prophet model to disk."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        pickle.dump(model, f)
    print(f"  Model saved to: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="ARIA V2 Forecasting Pipeline")
    parser.add_argument("--data-path",     required=True)
    parser.add_argument("--chiller-id",    default="CHILLER-001")
    parser.add_argument("--sensor",        default="discharge_pressure",
                        choices=list(SENSOR_THRESHOLDS.keys()) + ["suction_temp", "compressor_current"])
    parser.add_argument("--horizon",       type=int, default=24)
    parser.add_argument("--model-output",  default="ml/models/prophet_v1.pkl")
    parser.add_argument("--metrics-output", default="ml/evaluation/forecast_metrics_v1.json")
    parser.add_argument("--mlflow-uri",    default="http://localhost:5000")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  ARIA V2 — Forecasting Pipeline")
    print(f"  Chiller: {args.chiller_id} | Sensor: {args.sensor}")
    print(f"  Horizon: {args.horizon}h | Model: Prophet")
    print(f"{'='*60}\n")

    # 1. Load data
    df = load_and_prepare_data(args.data_path, args.chiller_id, args.sensor)

    # 2. Train model
    model, metrics, _ = train_prophet_model(df, args.sensor, args.horizon)

    # 3. Generate forward forecast
    forecast_df = generate_forecast(model, args.horizon)

    # 4. Estimate TTF
    ttf = estimate_time_to_failure(forecast_df, args.sensor, "warning")
    metrics["ttf_hours"] = ttf.get("ttf_hours")
    metrics["ttf_confidence"] = ttf.get("confidence")

    if ttf["ttf_hours"] is not None:
        print(f"\n  ⚠️  TTF Estimate: {ttf['ttf_hours']:.1f}h until {args.sensor} "
              f"reaches {ttf['threshold_value']} (confidence: {ttf['confidence']})")
    else:
        print(f"\n  ✅ No threshold breach predicted in the next {args.horizon}h")

    # 5. Save model
    save_model(model, args.model_output)

    # 6. Save metrics
    Path(args.metrics_output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.metrics_output, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"  Metrics saved to: {args.metrics_output}")

    # 7. Log to MLflow (non-blocking)
    params = {
        "model_type":   "prophet",
        "sensor_name":  args.sensor,
        "chiller_id":   args.chiller_id,
        "horizon_hours": args.horizon,
        "changepoint_prior_scale": 0.05,
    }
    log_to_mlflow(model, metrics, params, args.model_output, args.mlflow_uri)

    print(f"\n  Pipeline completed successfully.\n")


if __name__ == "__main__":
    main()
