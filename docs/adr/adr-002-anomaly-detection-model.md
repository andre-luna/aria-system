# ADR-002: Anomaly Detection Model — Isolation Forest for V1

**Status:** Accepted  
**Date:** 2026-03-25  
**Author:** André Leardine  

---

## Context

ARIA needs to detect anomalies in multivariate time-series sensor data from NH₃ refrigeration systems. The key constraints are:

1. **No labeled anomaly data available at training time.** In industrial settings, equipment failures are rare events. We cannot assume a labeled dataset of "normal" vs. "anomalous" readings.
2. **Multiple fault types.** The system must detect refrigerant leaks, condenser fouling, and compressor bearing wear — each with a different sensor signature.
3. **Real-time inference required.** The model must score incoming readings with p95 latency < 50ms.
4. **Interpretability matters.** Maintenance engineers need to understand *why* a reading was flagged as anomalous.

## Options Considered

| Model | Type | Labeled Data | Training Time | Inference Speed | Interpretability |
|---|---|---|---|---|---|
| **Isolation Forest** | Unsupervised | Not required | < 1s | Very fast | Medium |
| **One-Class SVM** | Unsupervised | Not required | Slow (large datasets) | Slow | Low |
| **Autoencoder (PyTorch)** | Unsupervised | Not required | Minutes | Fast | Low |
| **LSTM Autoencoder** | Unsupervised | Not required | Hours | Medium | Very low |
| **XGBoost Classifier** | Supervised | Required | Fast | Very fast | High |

## Decision

**Isolation Forest** for V1, with **Autoencoder (PyTorch)** planned for V2 as a comparison model.

## Rationale

**Isolation Forest** wins on the V1 constraints:

- **No labeled data required.** It learns the structure of normal operation and flags deviations. This matches our real-world constraint perfectly.
- **Handles multivariate data natively.** Our 8-sensor feature vector is well within Isolation Forest's sweet spot.
- **Fast training and inference.** Training on 50,000 readings takes < 500ms. Inference on a single reading takes < 1ms. This gives us significant headroom for the p95 < 50ms target.
- **Contamination parameter.** The `contamination` hyperparameter (expected fraction of anomalies) can be tuned based on domain knowledge. For NH₃ chillers operating normally, we estimate < 2% of readings are anomalous.
- **Feature importance via SHAP.** While Isolation Forest doesn't natively explain *which* features drove an anomaly score, SHAP values can be computed post-hoc to tell maintenance engineers "this reading was flagged primarily because discharge_pressure was 3.2σ above the training mean."

**Why not One-Class SVM?**  
One-Class SVM scales poorly with dataset size (O(n²) training complexity) and has no meaningful advantage over Isolation Forest for our use case.

**Why not Autoencoder for V1?**  
An Autoencoder would provide richer reconstruction-based anomaly scores (the reconstruction error per sensor gives a natural feature-level explanation). However, it requires more careful architecture design, hyperparameter tuning, and training time. For V1, we prioritize getting the end-to-end pipeline working. The Autoencoder will be trained in V2 and compared against Isolation Forest using the same evaluation framework.

**Why not XGBoost Classifier?**  
XGBoost requires labeled data. We don't have it. In V2, we will explore semi-supervised approaches where confirmed fault events (from maintenance logs) are used to fine-tune a classifier on top of the unsupervised anomaly scores.

## Implementation Notes

```python
from sklearn.ensemble import IsolationForest

model = IsolationForest(
    n_estimators=200,        # More trees = more stable scores
    contamination=0.02,      # Expected ~2% anomaly rate in normal operation
    max_features=1.0,        # Use all 8 sensor features
    random_state=42,         # Reproducibility
    n_jobs=-1                # Parallel training
)
```

The model is trained on 30 days of simulated normal operation data (no injected faults). The `contamination` parameter is set to 0.02 based on domain knowledge: a well-maintained NH₃ chiller operating normally should have < 2% of readings outside expected bounds.

## Evaluation Framework

The model is evaluated on a held-out test set containing:
- 8,500 normal readings (85%)
- 500 anomalous readings across 3 fault scenarios (15%)
  - Refrigerant leak: 200 readings
  - Condenser fouling: 150 readings
  - Compressor bearing wear: 150 readings

**Target metrics for V1:**
- Precision ≥ 0.85
- Recall ≥ 0.80
- F1 ≥ 0.82

## Consequences

The Isolation Forest model is serialized to `ml/models/isolation_forest_v1.pkl` and loaded at API startup. Model versioning (MLflow Model Registry) will be added in V2.
