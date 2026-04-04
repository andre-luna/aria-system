# ARIA — Airflow DAG Structure (V2)

ARIA uses Apache Airflow to orchestrate two production DAGs that run continuously in the background, ensuring data quality and automated model retraining.

---

## DAG 1: `aria_data_quality_pipeline`

**Schedule:** Every 30 minutes (`*/30 * * * *`)  
**Purpose:** Validate incoming sensor data, detect drift, and trigger alerts.

```
aria_data_quality_pipeline
│
├── [check_db_connection]          PythonOperator
│   └── Verifies TimescaleDB connectivity before proceeding
│
├── [extract_recent_readings]      PythonOperator
│   └── Pulls last 30min of sensor readings via SQLAlchemy
│
├── [validate_data_schema]         PythonOperator
│   └── Checks for nulls, out-of-range values, missing chillers
│       Fails task if >5% of readings are invalid
│
├── [compute_statistical_profile]  PythonOperator
│   └── Calculates mean, std, percentiles per feature per chiller
│       Stores result in TimescaleDB continuous aggregate
│
├── [run_drift_detection]          PythonOperator
│   └── Runs KS Test + PSI against 7-day reference window
│       Flags features with drift_score > 0.3
│
├── [evaluate_drift_threshold]     BranchPythonOperator
│   ├── [drift_ok]                 → log_quality_report
│   └── [drift_detected]          → trigger_retraining_dag
│
├── [log_quality_report]           PythonOperator
│   └── Writes quality metrics to TimescaleDB + MLflow
│
└── [trigger_retraining_dag]       TriggerDagRunOperator
    └── Triggers aria_retraining_pipeline if drift > threshold
```

**Sample Task Log Output:**
```
[2025-04-04 14:30:01] INFO - Extracting readings: 2025-04-04T14:00:00 to 14:30:00
[2025-04-04 14:30:02] INFO - Records fetched: 1,440 (4 chillers × 6 sensors × 60 readings)
[2025-04-04 14:30:03] INFO - Validation: 1,437 valid, 3 null (0.2%) — PASS
[2025-04-04 14:30:05] INFO - Drift check: suction_pressure KS=0.78 PSI=0.31 — DRIFT DETECTED
[2025-04-04 14:30:05] INFO - Overall drift score: 0.23 (threshold: 0.25) — BELOW THRESHOLD
[2025-04-04 14:30:06] INFO - Quality report logged to MLflow run: qc_20250404_1430
[2025-04-04 14:30:06] INFO - DAG completed successfully in 5.2s
```

---

## DAG 2: `aria_retraining_pipeline`

**Schedule:** Daily at 02:00 UTC (`0 2 * * *`) + on-demand trigger  
**Purpose:** Retrain the anomaly detection model and promote if improved.

```
aria_retraining_pipeline
│
├── [check_training_data_volume]   PythonOperator
│   └── Ensures at least 10,000 labeled readings available
│       Fails if insufficient data
│
├── [extract_training_dataset]     PythonOperator
│   └── Pulls 30-day window from TimescaleDB
│       Applies feature engineering pipeline
│
├── [run_data_quality_checks]      PythonOperator
│   └── Validates training set: class balance, feature distributions
│
├── [train_isolation_forest]       PythonOperator
│   └── Trains new model with current hyperparameters
│       Logs to MLflow: params, metrics, artifacts
│
├── [evaluate_model]               PythonOperator
│   └── Evaluates on held-out test set (last 7 days)
│       Computes: F1, Precision, Recall, AUC-ROC
│
├── [compare_with_production]      BranchPythonOperator
│   ├── [model_improved]           → promote_to_staging → promote_to_production
│   └── [model_regressed]         → archive_run → notify_team
│
├── [promote_to_staging]           PythonOperator
│   └── Registers model in MLflow as "Staging"
│       Runs shadow mode inference for 1h
│
├── [promote_to_production]        PythonOperator
│   └── Promotes model to "Production" in MLflow registry
│       Triggers backend model reload via API call
│
└── [notify_team]                  PythonOperator
    └── Logs result to audit trail
        Sends alert if model regressed
```

**Sample MLflow Experiment Log:**
```
Run: iso_forest_v1.3.0
├── Parameters
│   ├── n_estimators: 200
│   ├── contamination: 0.05
│   ├── max_features: 14
│   └── training_days: 30
├── Metrics
│   ├── f1_score: 0.941       (baseline: 0.918) ↑ +2.5%
│   ├── precision: 0.952      (baseline: 0.924) ↑ +3.0%
│   ├── recall: 0.931         (baseline: 0.912) ↑ +2.1%
│   └── auc_roc: 0.978        (baseline: 0.961) ↑ +1.8%
├── Artifacts
│   ├── isolation_forest_v1.3.0.pkl  (2.4 MB)
│   ├── scaler_v1.3.0.pkl            (0.1 MB)
│   └── feature_config.json          (0.8 KB)
└── Tags
    ├── promoted_to: production
    └── promotion_reason: F1 improved by 2.5% (threshold: 1%)
```
