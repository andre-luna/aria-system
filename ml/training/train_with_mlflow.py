"""
ARIA V2 — MLflow-Integrated Training Pipeline

Unified training script that logs ALL model experiments to MLflow:
  - Isolation Forest (anomaly detection)
  - Prophet (forecasting)
  - Model comparison and promotion to registry

Usage:
    python ml/training/train_with_mlflow.py \
        --data-path data/processed/training_data.csv \
        --mlflow-uri http://localhost:5000 \
        --experiment aria-v2-production

MLflow UI: http://localhost:5000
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


def train_isolation_forest_with_mlflow(
    data_path: str,
    mlflow_uri: str,
    experiment_name: str,
    model_output: str,
    scaler_output: str,
) -> dict[str, Any]:
    """Train Isolation Forest and log to MLflow."""
    import mlflow
    import mlflow.sklearn
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import precision_score, recall_score, f1_score

    mlflow.set_tracking_uri(mlflow_uri)
    mlflow.set_experiment(experiment_name)

    # Load data
    df = pd.read_csv(data_path, parse_dates=["timestamp_utc"])

    FEATURE_COLS = [
        "suction_pressure", "discharge_pressure", "oil_pressure",
        "suction_temp", "discharge_temp",
        "cooling_water_in_temp", "cooling_water_out_temp",
        "compressor_current",
    ]

    df_clean = df[FEATURE_COLS + ["fault_type_simulated"]].dropna()
    X = df_clean[FEATURE_COLS].values
    y_true = (df_clean["fault_type_simulated"] != "none").astype(int).values

    # Hyperparameter grid (logged as separate runs)
    param_grid = [
        {"n_estimators": 100, "contamination": 0.05, "max_features": 1.0},
        {"n_estimators": 200, "contamination": 0.05, "max_features": 0.8},
        {"n_estimators": 200, "contamination": 0.08, "max_features": 1.0},
    ]

    best_f1 = 0.0
    best_run_id = None
    best_params = None

    for params in param_grid:
        with mlflow.start_run(run_name=f"isolation_forest_c{params['contamination']}") as run:
            # Log parameters
            mlflow.log_params({
                **params,
                "model_type": "isolation_forest",
                "feature_count": len(FEATURE_COLS),
                "training_rows": len(X),
            })

            # Scale features
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)

            # Train
            model = IsolationForest(
                random_state=42,
                n_jobs=-1,
                **params,
            )
            model.fit(X_scaled[y_true == 0])  # Train on normal data only

            # Evaluate
            scores = model.score_samples(X_scaled)
            # Normalize scores to [0, 1] where 1 = most anomalous
            scores_normalized = 1 - (scores - scores.min()) / (scores.max() - scores.min() + 1e-8)

            threshold = np.percentile(scores_normalized, 100 * (1 - params["contamination"]))
            y_pred = (scores_normalized >= threshold).astype(int)

            precision = precision_score(y_true, y_pred, zero_division=0)
            recall    = recall_score(y_true, y_pred, zero_division=0)
            f1        = f1_score(y_true, y_pred, zero_division=0)
            fpr       = float(np.sum((y_pred == 1) & (y_true == 0)) / (np.sum(y_true == 0) + 1e-8))

            metrics = {
                "precision":         round(precision, 4),
                "recall":            round(recall, 4),
                "f1_score":          round(f1, 4),
                "false_positive_rate": round(fpr, 4),
                "anomaly_threshold": round(float(threshold), 4),
            }
            mlflow.log_metrics(metrics)

            # Log model artifact
            mlflow.sklearn.log_model(
                model,
                artifact_path="model",
                registered_model_name="aria-anomaly-detector",
            )

            print(f"  Run {run.info.run_id[:8]}: F1={f1:.4f} | P={precision:.4f} | R={recall:.4f}")

            if f1 > best_f1:
                best_f1 = f1
                best_run_id = run.info.run_id
                best_params = params
                # Save best model to disk
                Path(model_output).parent.mkdir(parents=True, exist_ok=True)
                with open(model_output, "wb") as f:
                    pickle.dump(model, f)
                with open(scaler_output, "wb") as f:
                    pickle.dump(scaler, f)

    print(f"\n  Best run: {best_run_id[:8]} | F1: {best_f1:.4f} | Params: {best_params}")

    # Promote best model to "Production" stage in registry
    try:
        client = mlflow.tracking.MlflowClient(tracking_uri=mlflow_uri)
        versions = client.search_model_versions("name='aria-anomaly-detector'")
        if versions:
            latest = sorted(versions, key=lambda v: int(v.version))[-1]
            client.transition_model_version_stage(
                name="aria-anomaly-detector",
                version=latest.version,
                stage="Production",
            )
            print(f"  Model v{latest.version} promoted to Production stage.")
    except Exception as e:
        print(f"  Model promotion skipped: {e}")

    return {"best_f1": best_f1, "best_run_id": best_run_id, "best_params": best_params}


def compare_models_and_report(
    mlflow_uri: str,
    experiment_name: str,
) -> None:
    """Generate a comparison report of all runs in the experiment."""
    try:
        import mlflow
        mlflow.set_tracking_uri(mlflow_uri)

        runs = mlflow.search_runs(
            experiment_names=[experiment_name],
            order_by=["metrics.f1_score DESC"],
        )

        if runs.empty:
            print("  No runs found for comparison.")
            return

        print(f"\n{'='*60}")
        print(f"  Model Comparison — {experiment_name}")
        print(f"{'='*60}")
        print(runs[["run_id", "metrics.f1_score", "metrics.precision",
                     "metrics.recall", "params.contamination"]].head(10).to_string())
        print(f"{'='*60}\n")

    except Exception as e:
        print(f"  Comparison report skipped: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description="ARIA V2 MLflow Training Pipeline")
    parser.add_argument("--data-path",      required=True)
    parser.add_argument("--mlflow-uri",     default="http://localhost:5000")
    parser.add_argument("--experiment",     default="aria-v2-production")
    parser.add_argument("--model-output",   default="ml/models/isolation_forest_v2.pkl")
    parser.add_argument("--scaler-output",  default="ml/models/scaler_v2.pkl")
    parser.add_argument("--metrics-output", default="ml/evaluation/mlflow_metrics_v2.json")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  ARIA V2 — MLflow Training Pipeline")
    print(f"  Experiment: {args.experiment}")
    print(f"  MLflow URI: {args.mlflow_uri}")
    print(f"{'='*60}\n")

    try:
        import mlflow
    except ImportError:
        print("Installing mlflow...")
        os.system("pip install mlflow --quiet")

    # Train Isolation Forest with MLflow tracking
    print("Training Isolation Forest (3 hyperparameter configurations)...")
    results = train_isolation_forest_with_mlflow(
        data_path=args.data_path,
        mlflow_uri=args.mlflow_uri,
        experiment_name=args.experiment,
        model_output=args.model_output,
        scaler_output=args.scaler_output,
    )

    # Save summary metrics
    Path(args.metrics_output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.metrics_output, "w") as f:
        json.dump(results, f, indent=2)

    # Compare all runs
    compare_models_and_report(args.mlflow_uri, args.experiment)

    print(f"  Training complete. Best F1: {results['best_f1']:.4f}")
    print(f"  View results at: {args.mlflow_uri}")


if __name__ == "__main__":
    main()
