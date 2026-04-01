# ADR-005: V2 Architecture and Expansion

## Status
Accepted

## Context
ARIA V1 successfully established a baseline for real-time anomaly detection in industrial refrigeration systems using an Isolation Forest model, PostgreSQL, FastAPI, and React. However, to meet enterprise-grade requirements and provide deeper predictive insights, the system needs to evolve. 

Key limitations of V1:
1. **Storage:** Standard PostgreSQL is not optimized for high-volume time-series data, leading to performance degradation over time.
2. **ML Capabilities:** V1 only detects point-in-time anomalies. It lacks forecasting capabilities to predict future states (e.g., predicting when a threshold will be breached).
3. **MLOps:** V1 lacks model versioning, experiment tracking, and drift monitoring, making it difficult to manage models in production.
4. **Observabilidade:** V1 lacks comprehensive system and business metrics monitoring.

## Decision
We will expand ARIA to V2 by introducing the following architectural components:

1. **Time-Series Database:** Migrate sensor data storage from standard PostgreSQL to **TimescaleDB** (a PostgreSQL extension). This provides automatic partitioning (hypertable), continuous aggregates, and optimized time-series queries while maintaining SQL compatibility.
2. **Forecasting Pipeline:** Implement a forecasting model (Prophet or LSTM) to predict future sensor values and estimate Time-to-Failure (TTF).
3. **MLOps Platform:** Integrate **MLflow** for experiment tracking, model versioning, and model registry.
4. **Drift Monitoring:** Integrate **Evidently AI** to monitor data drift and concept drift in production, triggering alerts when the model's performance degrades.
5. **Observability Stack:** Deploy **Prometheus** for metrics scraping and **Grafana** for system and business dashboards.
6. **Data Orchestration:** Introduce **Apache Airflow** to orchestrate batch data processing, model retraining, and evaluation pipelines.

## Consequences

### Positive
- **Scalability:** TimescaleDB will handle significantly higher ingestion rates and provide faster aggregations for the frontend.
- **Predictive Power:** Forecasting adds immense business value by allowing proactive maintenance scheduling.
- **Reliability:** MLflow and Evidently AI ensure that the models in production are tracked, versioned, and monitored for degradation.
- **Visibility:** Prometheus and Grafana provide deep insights into system health and API performance.

### Negative
- **Complexity:** The infrastructure footprint increases significantly. The Docker Compose setup will become more complex, requiring more memory and CPU to run locally.
- **Learning Curve:** Introduces new tools (Airflow, MLflow, Prometheus) that require specific domain knowledge to maintain.

## Implementation Plan
1. Update `docker-compose.yml` to include TimescaleDB, MLflow, Prometheus, Grafana, and Airflow.
2. Migrate the database schema to use TimescaleDB hypertables.
3. Develop the forecasting model and integrate it into the FastAPI backend.
4. Instrument the FastAPI backend with Prometheus metrics and Evidently AI drift calculation.
5. Create Airflow DAGs for automated retraining.
6. Update the React frontend to visualize forecasts and drift metrics.
