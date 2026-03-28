<div align="center">
  
# 🧊 ARIA
**Autonomous Reliability & Intelligence Analytics**

[![CI Pipeline](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml/badge.svg)](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-3110/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB.svg?logo=react)](https://reactjs.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg?logo=docker)](https://www.docker.com/)

*An enterprise-grade, end-to-end AI platform for real-time anomaly detection in industrial NH₃ refrigeration systems.*

[Architecture](#architecture) • [Key Features](#key-features) • [Quick Start](#quick-start) • [Documentation](#documentation)

</div>

---

## 🎯 The Problem

Industrial refrigeration systems (specifically large-scale Ammonia/NH₃ chillers) are critical infrastructure in food processing, logistics, and manufacturing. When they fail, the costs are catastrophic: product loss, massive energy waste, and severe safety hazards.

Despite generating gigabytes of sensor data (pressure, temperature, current), **over 70% of this data is never used for predictive insights**. Maintenance is largely reactive or time-based, leading to unexpected downtime.

## 💡 The Solution: ARIA

**ARIA** is a production-ready platform that bridges the gap between raw industrial telemetry and actionable intelligence. It ingests high-frequency sensor data, applies Machine Learning (Isolation Forests) for real-time anomaly detection, and provides a unified operational dashboard.

This is not a Jupyter Notebook experiment. ARIA is built with a **production-first mindset**, featuring strict data validation, robust API design, containerized deployment, and CI/CD pipelines.

---

## 🏗️ Architecture (V2)

ARIA V2 é uma plataforma multidisciplinar com 6 camadas integradas:

```mermaid
graph TD
    subgraph "Edge / Plant"
        S[NH3 Chiller Sensors] -->|High-frequency Telemetry| Sim[Data Simulator]
    end

    subgraph "ARIA Platform V2 (Docker Compose)"
        Sim -->|POST /api/v1/ingest| API[FastAPI Backend]

        API <-->|Read/Write| DB[(TimescaleDB)]
        API <-->|Load Model| ML[ML Inference Service]
        API -->|Metrics| PROM[Prometheus]
        PROM --> GRAF[Grafana]

        UI[React Dashboard V2] <-->|REST / Polling| API

        DB -->|Extract| AF[Airflow DAGs]
        AF -->|Drift Check| DRIFT[Drift Detection]
        DRIFT -->|Retrain Trigger| TRAIN[Training Pipeline]
        TRAIN -->|Log Experiment| MLFLOW[MLflow Registry]
        MLFLOW -->|Promote Model| API
    end
```

### Tech Stack

| Categoria | Tecnologias |
|-----------|-------------|
| **Data & Storage** | TimescaleDB, Pandas, SQLAlchemy |
| **Machine Learning** | Scikit-Learn (Isolation Forest), Prophet (Forecasting) |
| **MLOps & Orchestration** | MLflow, Apache Airflow |
| **Drift Detection** | SciPy (KS Test), PSI |
| **Backend / Serving** | FastAPI, Pydantic, Uvicorn |
| **Frontend** | React 18, Vite, TailwindCSS, Recharts, TypeScript |
| **Observability** | Prometheus, Grafana |
| **DevOps** | Docker, Docker Compose, GitHub Actions |

---

## ✨ Key Features (V2)

### 1. Physics-Informed Data Validation
Before any data hits the database or the ML model, it passes through strict Pydantic validators that enforce thermodynamic consistency (e.g., *Discharge pressure must always be higher than suction pressure*).

### 2. Real-Time ML Inference (< 50ms)
The backend implements a Singleton inference service that keeps the trained Isolation Forest model in memory. It engineers features on-the-fly (like compression ratio and temperature deltas) and scores anomalies in milliseconds.

### 3. Heuristic Fault Classification
When an anomaly is detected, ARIA doesn't just alert; it classifies the likely root cause (e.g., *Condenser Fouling*, *Refrigerant Leak*, *Bearing Wear*) based on multi-variate sensor patterns.

### 4. Forecasting & Time-To-Failure (TTF)
Prophet models predict the future trajectory of each sensor and estimate when a critical threshold will be breached, giving operators actionable lead time before a failure occurs.

### 5. Automated MLOps with Airflow + MLflow
Two production DAGs run continuously: a data quality pipeline (every 30 min) and a retraining pipeline (daily). If data drift is detected (KS Test score > 25%), retraining is triggered automatically. New models are only promoted to production if they outperform the current baseline by > 1% F1.

### 6. Full Observability Stack
Prometheus scrapes API metrics (request latency, inference count, anomaly rate). Grafana provides pre-provisioned dashboards for both operational and infrastructure monitoring.

### 7. Dashboard V2 with 4 Tabs
A dark-mode React dashboard with dedicated views for: **Visão Geral** (real-time anomaly scores), **Previsão** (forecast charts with confidence bands and TTF), **Drift** (per-feature drift breakdown), and **MLOps** (model registry status and retraining schedule).

---

## 🚀 Quick Start

Get ARIA running locally in under 3 minutes using Docker Compose.

### Prerequisites
- Docker & Docker Compose
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/andre-luna/aria-system.git
   cd aria-system
   ```

2. **Start the full V2 infrastructure** *(requires 8GB+ RAM)*
   ```bash
   docker-compose up -d
   ```

3. **Generate data & train the models**
   ```bash
   # Generate 30 days of historical data
   docker-compose run --rm simulator python data/simulator/chiller_simulator.py --mode batch --days 30 --output data/processed/training_data.csv

   # Train anomaly detection model (logs to MLflow)
   docker-compose run --rm backend python ml/training/train_with_mlflow.py --data-path data/processed/training_data.csv

   # Train forecasting model (Prophet)
   docker-compose run --rm backend python ml/training/train_forecaster.py --data-path data/processed/training_data.csv

   # Restart backend to load new models
   docker-compose restart backend
   ```

4. **Start the real-time simulator**
   ```bash
   docker-compose --profile simulator up simulator -d
   ```

5. **Access the interfaces**
   | Service | URL | Credentials |
   |---------|-----|-------------|
   | Dashboard React | http://localhost:3000 | — |
   | API Docs (Swagger) | http://localhost:8000/docs | — |
   | MLflow UI | http://localhost:5000 | — |
   | Airflow UI | http://localhost:8080 | admin / admin |
   | Grafana | http://localhost:3001 | admin / admin |
   | Prometheus | http://localhost:9090 | — |

For detailed setup instructions, see the [Setup Guide](docs/guides/setup.md).

---

## 📚 Documentation

ARIA's design decisions are documented using Architecture Decision Records (ADRs).

- [ADR-001: V1 Architecture](docs/adr/adr-001-v1-architecture.md)
- [ADR-002: Anomaly Detection Model](docs/adr/adr-002-anomaly-detection-model.md)
- [ADR-003: Storage Strategy](docs/adr/adr-003-storage-strategy.md)
- [ADR-004: API Framework](docs/adr/adr-004-api-framework.md)
- [ADR-005: V2 Architecture Overview](docs/adr/adr-005-v2-architecture.md)
- [ADR-006: MLOps & Observability Stack](docs/adr/adr-006-v2-mlops-observability.md)

---

## 🗺️ Roadmap

ARIA is being developed in three strategic phases:

- [x] **V1:** Foundation, real-time ingestion, Isolation Forest anomaly detection, FastAPI serving, React dashboard.
- [x] **V2 (Current):** TimescaleDB, Prophet Forecasting + TTF, MLflow Model Registry, Apache Airflow DAGs, Drift Detection, Prometheus + Grafana, Dashboard V2.
- [ ] **V3:** RAG/LLM integration for operational Q&A, Kubernetes (Helm), Kafka streaming, advanced LSTM models.

---

## 👨‍💻 Author

**André Leardine**  
*Mechanical Engineer transitioning to AI Engineering & MLOps.*  
Passionate about applying AI to solve complex industrial problems.

[LinkedIn](https://www.linkedin.com/in/andre-leardine/) • [GitHub](https://github.com/andre-luna)
