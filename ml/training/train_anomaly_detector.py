"""
ARIA — Anomaly Detection Model Training

Trains an Isolation Forest model on NH₃ chiller sensor data.
Produces a serialized model artifact and an evaluation report.

Usage:
    python train_anomaly_detector.py --data-path data/processed/training_data.csv
    python train_anomaly_detector.py --generate-data --n-normal 50000

Design decisions documented in: docs/adr/adr-002-anomaly-detection-model.md
"""

import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from data.simulator.chiller_simulator import ChillerSimulator, FaultType

# ---------------------------------------------------------------------------
# Feature Engineering
# ---------------------------------------------------------------------------

FEATURE_COLUMNS = [
    "suction_pressure",
    "discharge_pressure",
    "oil_pressure",
    "suction_temp",
    "discharge_temp",
    "cooling_water_in_temp",
    "cooling_water_out_temp",
    "compressor_current",
]

ENGINEERED_FEATURES = [
    # Compression ratio: key indicator of system efficiency
    # Normal: ~4-6x, High: indicates condenser fouling or refrigerant issues
    "compression_ratio",

    # Subcooling/superheat approximation
    # Discharge-to-suction temp delta: should be stable in normal operation
    "temp_delta_discharge_suction",

    # Cooling water temperature rise: indicator of heat transfer efficiency
    "cooling_water_temp_rise",

    # Current-to-pressure ratio: indicator of compressor efficiency
    "current_per_bar_discharge",
]


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add domain-specific engineered features.
    
    These features encode thermodynamic relationships that are meaningful
    for NH₃ refrigeration systems and improve anomaly detection accuracy.
    """
    df = df.copy()

    # Compression ratio (dimensionless)
    # High compression ratio → condenser fouling or refrigerant leak
    df["compression_ratio"] = df["discharge_pressure"] / df["suction_pressure"].clip(lower=0.1)

    # Temperature delta across compressor
    # Abnormally high → poor compression efficiency
    df["temp_delta_discharge_suction"] = df["discharge_temp"] - df["suction_temp"]

    # Cooling water temperature rise
    # Low rise → poor heat transfer (fouled condenser)
    # Very high rise → insufficient water flow
    df["cooling_water_temp_rise"] = df["cooling_water_out_temp"] - df["cooling_water_in_temp"]

    # Current per bar of discharge pressure
    # Rising over time → compressor efficiency degradation
    df["current_per_bar_discharge"] = df["compressor_current"] / df["discharge_pressure"].clip(lower=0.1)

    return df


def load_or_generate_data(
    data_path: str,
    n_normal: int = 50000,
    n_fault_per_type: int = 2000,
) -> pd.DataFrame:
    """Load existing dataset or generate a new one."""
    if os.path.exists(data_path):
        print(f"Loading dataset from {data_path}")
        df = pd.read_csv(data_path)
        print(f"Loaded {len(df)} readings")
        return df

    print(f"Dataset not found at {data_path}. Generating...")
    os.makedirs(os.path.dirname(data_path), exist_ok=True)

    all_readings = []

    # Normal operation
    print(f"  Generating {n_normal} normal readings...")
    sim = ChillerSimulator(chiller_id="CHILLER-001", fault_type=FaultType.NONE, random_seed=42)
    for i in range(n_normal):
        r = sim.generate_reading()
        all_readings.append(r.to_dict())

    # Fault scenarios
    for fault_type, seed in [
        (FaultType.REFRIGERANT_LEAK, 100),
        (FaultType.CONDENSER_FOULING, 200),
        (FaultType.BEARING_WEAR, 300),
    ]:
        print(f"  Generating {n_fault_per_type} readings for {fault_type.value}...")
        sim = ChillerSimulator(
            chiller_id="CHILLER-001",
            fault_type=fault_type,
            fault_start_after=100,
            fault_progression_rate=0.001,
            random_seed=seed,
        )
        for i in range(n_fault_per_type):
            r = sim.generate_reading()
            all_readings.append(r.to_dict())

    df = pd.DataFrame(all_readings)
    df["is_anomaly"] = df["fault_severity"] > 0.1
    df.to_csv(data_path, index=False)
    print(f"Dataset saved to {data_path} ({len(df)} readings)")
    return df


# ---------------------------------------------------------------------------
# Model Training
# ---------------------------------------------------------------------------

def train_model(
    df: pd.DataFrame,
    contamination: float = 0.02,
    n_estimators: int = 200,
    test_size: float = 0.2,
    model_output_path: str = "ml/models/isolation_forest_v1.pkl",
    scaler_output_path: str = "ml/models/scaler_v1.pkl",
    metrics_output_path: str = "ml/evaluation/metrics_v1.json",
) -> dict:
    """
    Train Isolation Forest model and evaluate on held-out test set.
    
    Returns evaluation metrics.
    """
    print("\n" + "="*60)
    print("ARIA Anomaly Detection Model Training")
    print("="*60)

    # Feature engineering
    print("\n[1/5] Engineering features...")
    df = engineer_features(df)

    all_features = FEATURE_COLUMNS + ENGINEERED_FEATURES
    X = df[all_features].values
    y = df["is_anomaly"].astype(int).values

    print(f"  Features: {len(all_features)}")
    print(f"  Total samples: {len(X)}")
    print(f"  Anomaly rate: {y.mean():.2%}")

    # Train/test split — stratified to preserve anomaly ratio
    print("\n[2/5] Splitting train/test sets...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=42, stratify=y
    )
    print(f"  Train: {len(X_train)} | Test: {len(X_test)}")

    # Feature scaling
    print("\n[3/5] Scaling features...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Model training
    print("\n[4/5] Training Isolation Forest...")
    print(f"  n_estimators={n_estimators}, contamination={contamination}")
    t0 = time.time()

    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        max_features=1.0,
        bootstrap=False,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train_scaled)

    train_time = time.time() - t0
    print(f"  Training time: {train_time:.2f}s")

    # Evaluation
    print("\n[5/5] Evaluating on test set...")

    # Isolation Forest returns -1 (anomaly) or 1 (normal)
    # Convert to binary: 1 = anomaly, 0 = normal
    t_inf = time.time()
    y_pred_raw = model.predict(X_test_scaled)
    inference_time = (time.time() - t_inf) * 1000  # ms
    y_pred = (y_pred_raw == -1).astype(int)

    # Anomaly scores (lower = more anomalous in sklearn's convention)
    # We negate to get: higher score = more anomalous
    anomaly_scores = -model.score_samples(X_test_scaled)
    # Normalize to [0, 1]
    score_min, score_max = anomaly_scores.min(), anomaly_scores.max()
    anomaly_scores_normalized = (anomaly_scores - score_min) / (score_max - score_min + 1e-8)

    precision = precision_score(y_test, y_pred, zero_division=0)
    recall = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    roc_auc = roc_auc_score(y_test, anomaly_scores_normalized)

    cm = confusion_matrix(y_test, y_pred)
    tn, fp, fn, tp = cm.ravel()

    metrics = {
        "model_type": "IsolationForest",
        "version": "v1",
        "n_features": len(all_features),
        "feature_names": all_features,
        "n_train_samples": len(X_train),
        "n_test_samples": len(X_test),
        "contamination": contamination,
        "n_estimators": n_estimators,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4),
        "true_positives": int(tp),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "false_positive_rate": round(fp / (fp + tn + 1e-8), 4),
        "train_time_seconds": round(train_time, 3),
        "inference_time_ms_per_1000": round(inference_time, 2),
        "inference_latency_p95_ms": round(inference_time / len(X_test) * 1000, 3),
    }

    print("\n" + "-"*40)
    print("EVALUATION RESULTS")
    print("-"*40)
    print(f"  Precision:          {precision:.4f}")
    print(f"  Recall:             {recall:.4f}")
    print(f"  F1 Score:           {f1:.4f}")
    print(f"  ROC-AUC:            {roc_auc:.4f}")
    print(f"  False Positive Rate:{fp/(fp+tn):.4f}")
    print(f"  True Positives:     {tp}")
    print(f"  False Positives:    {fp}")
    print(f"  False Negatives:    {fn}")
    print(f"  Inference (p95):    {metrics['inference_latency_p95_ms']:.3f}ms")
    print("-"*40)

    # Check against V1 targets
    targets = {"precision": 0.85, "recall": 0.80, "f1_score": 0.82}
    print("\nV1 TARGET VALIDATION:")
    all_passed = True
    for metric, target in targets.items():
        value = metrics[metric]
        passed = value >= target
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {metric}: {value:.4f} (target: {target}) {status}")
        if not passed:
            all_passed = False

    if all_passed:
        print("\n✅ All V1 targets met. Model ready for deployment.")
    else:
        print("\n⚠️  Some targets not met. Consider tuning contamination parameter.")

    # Save artifacts
    os.makedirs(os.path.dirname(model_output_path), exist_ok=True)
    os.makedirs(os.path.dirname(metrics_output_path), exist_ok=True)

    with open(model_output_path, "wb") as f:
        pickle.dump(model, f)
    print(f"\n✅ Model saved to {model_output_path}")

    with open(scaler_output_path, "wb") as f:
        pickle.dump(scaler, f)
    print(f"✅ Scaler saved to {scaler_output_path}")

    with open(metrics_output_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"✅ Metrics saved to {metrics_output_path}")

    # Save feature names for inference service
    feature_config = {
        "feature_columns": FEATURE_COLUMNS,
        "engineered_features": ENGINEERED_FEATURES,
        "all_features": all_features,
        "anomaly_threshold": 0.5,  # Normalized score threshold
        "high_confidence_threshold": 0.75,
    }
    feature_config_path = "ml/models/feature_config.json"
    with open(feature_config_path, "w") as f:
        json.dump(feature_config, f, indent=2)
    print(f"✅ Feature config saved to {feature_config_path}")

    return metrics


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Train ARIA Anomaly Detection Model")
    parser.add_argument("--data-path", default="data/processed/training_data.csv")
    parser.add_argument("--generate-data", action="store_true", help="Generate training data if not found")
    parser.add_argument("--n-normal", type=int, default=50000)
    parser.add_argument("--n-fault", type=int, default=2000)
    parser.add_argument("--contamination", type=float, default=0.02)
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--model-output", default="ml/models/isolation_forest_v1.pkl")
    parser.add_argument("--scaler-output", default="ml/models/scaler_v1.pkl")
    parser.add_argument("--metrics-output", default="ml/evaluation/metrics_v1.json")

    args = parser.parse_args()

    df = load_or_generate_data(
        data_path=args.data_path,
        n_normal=args.n_normal,
        n_fault_per_type=args.n_fault,
    )

    metrics = train_model(
        df=df,
        contamination=args.contamination,
        n_estimators=args.n_estimators,
        model_output_path=args.model_output,
        scaler_output_path=args.scaler_output,
        metrics_output_path=args.metrics_output,
    )

    return 0 if metrics["f1_score"] >= 0.82 else 1


if __name__ == "__main__":
    sys.exit(main())
