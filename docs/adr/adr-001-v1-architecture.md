# ADR-001: V1 Architecture — Layered Simplicity Over Premature Complexity

**Status:** Accepted  
**Date:** 2026-03-25  
**Author:** André Leardine  

---

## Context

ARIA is an end-to-end AI platform for industrial refrigeration monitoring. The full vision includes streaming ingestion (Kafka), orchestrated pipelines (Airflow), time-series storage (TimescaleDB), multiple ML models (Isolation Forest, LSTM, Autoencoder), a RAG/LLM layer, MLOps tooling (MLflow, Evidently), and Kubernetes deployment.

The risk with this vision is building infrastructure before validating the core value proposition: **can we reliably detect anomalies in NH₃ chiller sensor data and surface them in a useful interface?**

We need to answer this question before investing in Kafka, Airflow, and Kubernetes.

## Decision

For V1, we adopt a **layered simplicity** architecture:

- **Data Ingestion:** Python REST client (sensor simulator → FastAPI `/ingest` endpoint). No Kafka. No Airflow. Direct HTTP POST.
- **Storage:** PostgreSQL (vanilla, no TimescaleDB extension yet). Straightforward schema, well-understood tooling.
- **ML Model:** Isolation Forest (scikit-learn). Unsupervised, no labeled data required, fast to train, interpretable.
- **Serving:** FastAPI with synchronous inference for V1 (async in V2 after benchmarking).
- **Frontend:** React + Vite + TailwindCSS. Polling-based updates (WebSockets in V2).
- **Orchestration:** Docker Compose. Single `docker-compose up` brings everything up.

## Rationale

**Why not start with Kafka?**  
Kafka adds operational complexity (brokers, topics, consumer groups, offset management) that is not justified until we have validated the data model and processing logic. For V1 write volumes (< 1,000 readings/min), a REST endpoint is perfectly adequate and far easier to debug.

**Why not TimescaleDB from day one?**  
TimescaleDB is a PostgreSQL extension. Adding it in V2 requires only a schema migration and enabling the extension — the application layer does not change. Starting with vanilla PostgreSQL reduces setup friction and lets us focus on the data model.

**Why Isolation Forest over a deep learning model?**  
Industrial anomaly detection has a fundamental challenge: labeled anomaly data is scarce. Compressors don't fail often, and when they do, the failure mode may be novel. Isolation Forest is unsupervised (no labels needed), trains in < 1 second on our dataset, achieves competitive performance on our fault scenarios, and produces interpretable anomaly scores. An Autoencoder will be added in V2 for comparison.

**Why Docker Compose over Kubernetes?**  
Kubernetes is the right target for production. But for local development and portfolio demonstration, `docker-compose up` is the right tool. It's reproducible, well-understood, and lets any engineer clone the repo and have a running system in under 5 minutes. Kubernetes manifests are in `infra/kubernetes/` and will be activated in V3.

## Consequences

**Positive:**
- Any engineer can run the full system locally in < 5 minutes.
- The core value proposition (anomaly detection + dashboard) is demonstrable quickly.
- Each component is independently replaceable: swap Isolation Forest for Autoencoder, swap PostgreSQL for TimescaleDB, swap polling for WebSockets — without rewriting the system.

**Negative:**
- V1 cannot handle high-throughput streaming (> 10,000 readings/min). This is acceptable for V1.
- Polling-based dashboard updates introduce latency (configurable, default 5s). WebSockets in V2 will address this.
- No experiment tracking in V1. Model training is a one-off script. MLflow added in V2.

## Evolution Path

```
V1: Python REST → PostgreSQL → Isolation Forest → FastAPI → React (polling)
V2: + Kafka + Airflow + TimescaleDB + LSTM + MLflow + Prometheus/Grafana + WebSockets
V3: + Iceberg + ChromaDB + RAG/LLM + Kubernetes + Helm + ArgoCD
```

Each version is additive. V1 components are not thrown away — they are extended or replaced with backward-compatible upgrades.
