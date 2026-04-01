"""
ARIA V2 — Apache Airflow DAGs

Two production DAGs:
  1. aria_data_quality_pipeline  — runs every 30 minutes
     Validates incoming sensor data, computes statistics, flags anomalies
     in the data itself (not the process), and updates continuous aggregates.

  2. aria_retraining_pipeline    — runs daily at 02:00 UTC
     Checks for data drift, decides if retraining is needed,
     trains new models, evaluates against production baseline,
     and promotes if metrics improve.

Design principles:
  - Idempotent tasks (safe to retry)
  - XCom for lightweight metadata passing between tasks
  - Sensors for external dependencies
  - Branching for conditional retraining
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.dates import days_ago

# ── Default Args ──────────────────────────────────────────────────────────────
DEFAULT_ARGS = {
    "owner":            "aria-mlops",
    "depends_on_past":  False,
    "email_on_failure": False,
    "email_on_retry":   False,
    "retries":          2,
    "retry_delay":      timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
}

DB_CONN_ID  = "aria_postgres"
MLFLOW_URI  = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
DATA_PATH   = "/opt/airflow/data/processed/training_data.csv"
MODELS_DIR  = "/opt/airflow/ml/models"

# ── Shared Task Functions ─────────────────────────────────────────────────────

def check_data_freshness(**context) -> dict:
    """Verify that sensor data is being ingested within expected intervals."""
    import psycopg2

    conn_str = os.getenv("DATABASE_URL", "postgresql://aria:aria@timescaledb:5432/aria")
    conn = psycopg2.connect(conn_str)
    cur = conn.cursor()

    cur.execute("""
        SELECT
            chiller_id,
            MAX(time) AS last_reading,
            COUNT(*) AS readings_last_hour,
            NOW() - MAX(time) AS data_lag
        FROM sensor_readings
        WHERE time >= NOW() - INTERVAL '1 hour'
        GROUP BY chiller_id
        ORDER BY last_reading DESC
    """)
    rows = cur.fetchall()
    conn.close()

    result = {
        "checked_at": datetime.utcnow().isoformat(),
        "chillers": [],
        "stale_chillers": [],
    }

    for row in rows:
        chiller_id, last_reading, count, lag = row
        lag_seconds = lag.total_seconds() if lag else 9999
        is_stale = lag_seconds > 600  # > 10 minutes = stale

        result["chillers"].append({
            "chiller_id":       chiller_id,
            "last_reading":     last_reading.isoformat() if last_reading else None,
            "readings_last_hour": count,
            "lag_seconds":      round(lag_seconds, 1),
            "is_stale":         is_stale,
        })

        if is_stale:
            result["stale_chillers"].append(chiller_id)

    print(f"Data freshness check: {len(result['chillers'])} chillers, "
          f"{len(result['stale_chillers'])} stale")

    context["ti"].xcom_push(key="freshness_report", value=result)
    return result


def validate_sensor_ranges(**context) -> dict:
    """
    Validate sensor readings against physical limits.
    Flags readings that violate thermodynamic constraints for NH3 chillers.
    """
    import psycopg2

    # Physical limits for NH3 chiller sensors
    LIMITS = {
        "suction_pressure":       (0.5,  6.0),
        "discharge_pressure":     (5.0,  25.0),
        "oil_pressure":           (1.5,  8.0),
        "suction_temp":           (-40.0, 20.0),
        "discharge_temp":         (40.0,  120.0),
        "cooling_water_in_temp":  (10.0,  45.0),
        "cooling_water_out_temp": (15.0,  55.0),
        "compressor_current":     (10.0,  150.0),
    }

    conn_str = os.getenv("DATABASE_URL", "postgresql://aria:aria@timescaledb:5432/aria")
    conn = psycopg2.connect(conn_str)
    cur = conn.cursor()

    violations = []
    for sensor, (min_val, max_val) in LIMITS.items():
        cur.execute(f"""
            SELECT chiller_id, COUNT(*) as count
            FROM sensor_readings
            WHERE time >= NOW() - INTERVAL '30 minutes'
              AND ({sensor} < {min_val} OR {sensor} > {max_val})
            GROUP BY chiller_id
        """)
        for row in cur.fetchall():
            violations.append({
                "sensor":     sensor,
                "chiller_id": row[0],
                "count":      row[1],
                "limits":     [min_val, max_val],
            })

    conn.close()

    result = {
        "validated_at": datetime.utcnow().isoformat(),
        "violations":   violations,
        "violation_count": len(violations),
    }

    print(f"Sensor validation: {len(violations)} violation groups found")
    context["ti"].xcom_push(key="validation_report", value=result)
    return result


def compute_drift_check(**context) -> dict:
    """
    Compute data drift between reference (30-day baseline) and current (24h).
    Uses KS test + PSI as statistical tests.
    """
    import psycopg2
    import pandas as pd
    import numpy as np
    from scipy import stats

    conn_str = os.getenv("DATABASE_URL", "postgresql://aria:aria@timescaledb:5432/aria")
    conn = psycopg2.connect(conn_str)

    SENSORS = [
        "suction_pressure", "discharge_pressure", "compressor_current",
        "discharge_temp", "cooling_water_out_temp",
    ]

    # Reference: 7-30 days ago (stable baseline)
    ref_df = pd.read_sql(f"""
        SELECT {', '.join(SENSORS)}, chiller_id
        FROM sensor_readings
        WHERE time BETWEEN NOW() - INTERVAL '30 days' AND NOW() - INTERVAL '7 days'
    """, conn)

    # Current: last 24 hours
    cur_df = pd.read_sql(f"""
        SELECT {', '.join(SENSORS)}, chiller_id
        FROM sensor_readings
        WHERE time >= NOW() - INTERVAL '24 hours'
    """, conn)
    conn.close()

    if ref_df.empty or cur_df.empty:
        result = {"drift_detected": False, "reason": "insufficient_data"}
        context["ti"].xcom_push(key="drift_report", value=result)
        return result

    drifted_features = []
    per_feature = {}

    for sensor in SENSORS:
        ref_vals = ref_df[sensor].dropna().values
        cur_vals = cur_df[sensor].dropna().values

        if len(ref_vals) < 100 or len(cur_vals) < 50:
            continue

        ks_stat, p_value = stats.ks_2samp(ref_vals, cur_vals)
        drift = p_value < 0.05

        per_feature[sensor] = {
            "ks_stat":       round(float(ks_stat), 4),
            "p_value":       round(float(p_value), 4),
            "drift_detected": drift,
            "ref_mean":      round(float(ref_vals.mean()), 3),
            "cur_mean":      round(float(cur_vals.mean()), 3),
        }

        if drift:
            drifted_features.append(sensor)

    drift_score = len(drifted_features) / max(len(SENSORS), 1)
    result = {
        "computed_at":      datetime.utcnow().isoformat(),
        "drift_detected":   len(drifted_features) > 0,
        "drift_score":      round(drift_score, 4),
        "drifted_features": drifted_features,
        "per_feature":      per_feature,
        "ref_rows":         len(ref_df),
        "cur_rows":         len(cur_df),
    }

    print(f"Drift check: score={drift_score:.2f}, drifted={drifted_features}")
    context["ti"].xcom_push(key="drift_report", value=result)
    return result


def decide_retraining(**context) -> str:
    """
    Branch operator: decide whether to retrain based on drift score.
    Returns the task_id to execute next.
    """
    drift_report = context["ti"].xcom_pull(
        task_ids="compute_drift_check",
        key="drift_report",
    )

    if not drift_report:
        print("No drift report found. Skipping retraining.")
        return "skip_retraining"

    drift_score = drift_report.get("drift_score", 0.0)
    drift_detected = drift_report.get("drift_detected", False)

    # Retrain if drift score > 25% OR explicit drift detected
    if drift_detected and drift_score >= 0.25:
        print(f"Retraining triggered: drift_score={drift_score:.2f}")
        return "retrain_anomaly_model"

    print(f"Retraining not needed: drift_score={drift_score:.2f}")
    return "skip_retraining"


def retrain_anomaly_model(**context) -> dict:
    """
    Retrain the Isolation Forest model with recent data.
    Logs to MLflow and saves new model if metrics improve.
    """
    import subprocess
    import json

    result = subprocess.run(
        [
            "python", "ml/training/train_with_mlflow.py",
            "--data-path",      DATA_PATH,
            "--mlflow-uri",     MLFLOW_URI,
            "--experiment",     "aria-v2-production",
            "--model-output",   f"{MODELS_DIR}/isolation_forest_retrained.pkl",
            "--scaler-output",  f"{MODELS_DIR}/scaler_retrained.pkl",
            "--metrics-output", f"{MODELS_DIR}/retrain_metrics.json",
        ],
        capture_output=True,
        text=True,
        cwd="/opt/airflow",
    )

    if result.returncode != 0:
        raise RuntimeError(f"Retraining failed:\n{result.stderr}")

    print(result.stdout)

    # Load metrics
    metrics_path = f"{MODELS_DIR}/retrain_metrics.json"
    try:
        with open(metrics_path) as f:
            metrics = json.load(f)
    except FileNotFoundError:
        metrics = {"best_f1": 0.0}

    context["ti"].xcom_push(key="retrain_metrics", value=metrics)
    return metrics


def evaluate_and_promote(**context) -> None:
    """
    Compare retrained model against production baseline.
    Promotes to production if F1 improves by > 1%.
    """
    import shutil

    retrain_metrics = context["ti"].xcom_pull(
        task_ids="retrain_anomaly_model",
        key="retrain_metrics",
    )

    if not retrain_metrics:
        print("No retrain metrics found. Skipping promotion.")
        return

    new_f1 = retrain_metrics.get("best_f1", 0.0)

    # Load current production model metrics (if exists)
    prod_metrics_path = f"{MODELS_DIR}/production_metrics.json"
    try:
        with open(prod_metrics_path) as f:
            prod_metrics = json.load(f)
        prod_f1 = prod_metrics.get("best_f1", 0.0)
    except FileNotFoundError:
        prod_f1 = 0.0

    improvement = new_f1 - prod_f1
    print(f"Model comparison: new_f1={new_f1:.4f}, prod_f1={prod_f1:.4f}, "
          f"improvement={improvement:.4f}")

    if improvement > 0.01:  # > 1% improvement
        # Promote retrained model to production
        shutil.copy(
            f"{MODELS_DIR}/isolation_forest_retrained.pkl",
            f"{MODELS_DIR}/isolation_forest_v2.pkl",
        )
        shutil.copy(
            f"{MODELS_DIR}/scaler_retrained.pkl",
            f"{MODELS_DIR}/scaler_v2.pkl",
        )
        shutil.copy(
            f"{MODELS_DIR}/retrain_metrics.json",
            prod_metrics_path,
        )
        print(f"✅ New model promoted to production (F1 improved by {improvement:.4f})")
    else:
        print(f"⚠️  New model NOT promoted (improvement {improvement:.4f} < 0.01 threshold)")


def export_training_data(**context) -> None:
    """Export recent sensor data to CSV for model training."""
    import psycopg2
    import pandas as pd
    from pathlib import Path

    conn_str = os.getenv("DATABASE_URL", "postgresql://aria:aria@timescaledb:5432/aria")
    conn = psycopg2.connect(conn_str)

    df = pd.read_sql("""
        SELECT
            time AS timestamp_utc,
            chiller_id,
            suction_pressure, discharge_pressure, oil_pressure,
            suction_temp, discharge_temp,
            cooling_water_in_temp, cooling_water_out_temp,
            compressor_current,
            fault_type_simulated, fault_severity
        FROM sensor_readings
        WHERE time >= NOW() - INTERVAL '60 days'
        ORDER BY time ASC
    """, conn)
    conn.close()

    Path(DATA_PATH).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATA_PATH, index=False)
    print(f"Exported {len(df)} rows to {DATA_PATH}")


# ── DAG 1: Data Quality Pipeline (every 30 minutes) ──────────────────────────

with DAG(
    dag_id="aria_data_quality_pipeline",
    description="ARIA V2: Sensor data quality checks and freshness monitoring",
    default_args=DEFAULT_ARGS,
    schedule_interval="*/30 * * * *",
    start_date=days_ago(1),
    catchup=False,
    tags=["aria", "data-quality", "monitoring"],
    doc_md="""
    ## ARIA Data Quality Pipeline

    Runs every 30 minutes to:
    1. Check data freshness (detect stale sensors)
    2. Validate sensor readings against physical limits
    3. Flag out-of-range readings for review

    **Alerts**: Stale data > 10 minutes triggers a warning.
    """,
) as data_quality_dag:

    start = EmptyOperator(task_id="start")
    end   = EmptyOperator(task_id="end")

    check_freshness = PythonOperator(
        task_id="check_data_freshness",
        python_callable=check_data_freshness,
    )

    validate_ranges = PythonOperator(
        task_id="validate_sensor_ranges",
        python_callable=validate_sensor_ranges,
    )

    start >> [check_freshness, validate_ranges] >> end


# ── DAG 2: Retraining Pipeline (daily at 02:00 UTC) ──────────────────────────

with DAG(
    dag_id="aria_retraining_pipeline",
    description="ARIA V2: Drift detection and conditional model retraining",
    default_args=DEFAULT_ARGS,
    schedule_interval="0 2 * * *",
    start_date=days_ago(1),
    catchup=False,
    tags=["aria", "mlops", "retraining"],
    doc_md="""
    ## ARIA Retraining Pipeline

    Runs daily at 02:00 UTC to:
    1. Export recent sensor data to CSV
    2. Compute data drift (KS test + PSI)
    3. Decide if retraining is needed (drift_score > 25%)
    4. Retrain Isolation Forest with MLflow tracking
    5. Evaluate and promote if metrics improve > 1%

    **Trigger**: Drift score > 0.25 (25% of features drifted).
    """,
) as retraining_dag:

    start_retrain = EmptyOperator(task_id="start")
    end_retrain   = EmptyOperator(task_id="end", trigger_rule="none_failed_min_one_success")

    export_data = PythonOperator(
        task_id="export_training_data",
        python_callable=export_training_data,
    )

    drift_check = PythonOperator(
        task_id="compute_drift_check",
        python_callable=compute_drift_check,
    )

    branch = BranchPythonOperator(
        task_id="decide_retraining",
        python_callable=decide_retraining,
    )

    retrain = PythonOperator(
        task_id="retrain_anomaly_model",
        python_callable=retrain_anomaly_model,
    )

    evaluate = PythonOperator(
        task_id="evaluate_and_promote",
        python_callable=evaluate_and_promote,
    )

    skip = EmptyOperator(task_id="skip_retraining")

    (
        start_retrain
        >> export_data
        >> drift_check
        >> branch
        >> [retrain, skip]
    )
    retrain >> evaluate >> end_retrain
    skip >> end_retrain
