<div align="center">
  
# 🧊 ARIA
**Autonomous Reliability & Intelligence Analytics**

[![CI Pipeline](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml/badge.svg)](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-3110/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB.svg?logo=react)](https://reactjs.org/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5.svg?logo=kubernetes)](https://kubernetes.io/)
[![Kafka](https://img.shields.io/badge/Apache_Kafka-231F20.svg?logo=apachekafka)](https://kafka.apache.org/)

*An enterprise-grade, end-to-end AI platform for real-time anomaly detection, forecasting, and operational Q&A in industrial NH₃ refrigeration systems.*

[Architecture](#architecture) • [Key Features](#key-features) • [Quick Start](#quick-start) • [Documentation](#documentation)

</div>

---

## 🎯 The Problem

Industrial refrigeration systems (specifically large-scale Ammonia/NH₃ chillers) are critical infrastructure in food processing, logistics, and manufacturing. When they fail, the costs are catastrophic: product loss, massive energy waste, and severe safety hazards.

Despite generating gigabytes of sensor data (pressure, temperature, current), **over 70% of this data is never used for predictive insights**. Maintenance is largely reactive or time-based, leading to unexpected downtime.

## 💡 The Solution: ARIA

**ARIA** is a production-ready platform that bridges the gap between raw industrial telemetry and actionable intelligence. It ingests high-frequency sensor data, applies Machine Learning for real-time anomaly detection and forecasting, and provides a unified operational dashboard with an AI Copilot.

This is not a Jupyter Notebook experiment. ARIA is built with a **production-first mindset**, featuring strict data validation, robust API design, containerized deployment, event streaming, and CI/CD pipelines.

---

## 🏗️ Architecture (V3)

ARIA V3 is a comprehensive, cloud-native platform integrating Data Engineering, ML, MLOps, and GenAI:

```mermaid
graph TD
    subgraph "Edge / Plant"
    S[NH3 Chiller Sensors] -->|High-frequency Telemetry| Sim[Data Simulator]
    end

    subgraph "Event Streaming"
    Sim -->|Produce| KAFKA[Apache Kafka]
    end

    subgraph "ARIA Platform V3 (Kubernetes / Helm)"
    KAFKA -->|Consume| API[FastAPI Backend]

    API <-->|Read/Write| DB[(TimescaleDB)]
    API <-->|Vector Search| VDB[(pgvector)]
    API <-->|Load Models| ML[ML Inference Service]
    API -->|Metrics| PROM[Prometheus]
    PROM --> GRAF[Grafana]

    UI[React Dashboard V3] <-->|REST / WebSockets| API

    DB -->|Extract| AF[Airflow DAGs]
    AF -->|Drift Check| DRIFT[Drift Detection]
    DRIFT -->|Retrain Trigger| TRAIN[Training Pipeline]
    TRAIN -->|Log Experiment| MLFLOW[MLflow Registry]
    MLFLOW -->|Promote Model| API
    
    API <-->|RAG Q&A| LLM[LLM Service]
    end
```

### Tech Stack

| Category | Technologies |
|-----------|-------------|
| **Data & Storage** | TimescaleDB, pgvector, Pandas, SQLAlchemy |
| **Event Streaming** | Apache Kafka, Zookeeper |
| **Machine Learning** | PyTorch (BiLSTM), Scikit-Learn (Isolation Forest), Prophet |
| **GenAI / RAG** | LangChain, OpenAI/Anthropic, pgvector |
| **MLOps & Orchestration** | MLflow, Apache Airflow |
| **Drift Detection** | SciPy (KS Test), PSI |
| **Backend / Serving** | FastAPI, Pydantic, Uvicorn |
| **Frontend** | React 18, Vite, TailwindCSS, Recharts, TypeScript |
| **Observability** | Prometheus, Grafana |
| **DevOps & Cloud** | Kubernetes, Helm, Docker, GitHub Actions |

---

## ✨ Key Features (V3)

### 1. Real-Time Event Streaming (Kafka)
Sensor data is ingested via Apache Kafka, decoupling the data producers (chillers) from the consumers (backend services) and enabling highly scalable, real-time processing.

### 2. AI Copilot with RAG
An integrated chat interface allows operators to ask natural language questions about chiller operations, faults, and safety procedures. Answers are grounded in technical documentation (NR-36, IIAR 2) using Retrieval-Augmented Generation (RAG) with `pgvector`.

### 3. Advanced Forecasting (BiLSTM + Attention)
Beyond Prophet, V3 introduces a PyTorch-based Bidirectional LSTM model with Attention mechanisms for multivariate time-series forecasting, predicting complex interactions between pressures and temperatures.

### 4. Physics-Informed Data Validation
Before any data hits the database or the ML model, it passes through strict Pydantic validators that enforce thermodynamic consistency (e.g., *Discharge pressure must always be higher than suction pressure*).

### 5. Real-Time ML Inference (< 50ms)
The backend implements a Singleton inference service that keeps the trained models in memory. It engineers features on-the-fly and scores anomalies in milliseconds.

### 6. Automated MLOps with Airflow + MLflow
Production DAGs run continuously for data quality and retraining. If data drift is detected (KS Test score > 25%), retraining is triggered automatically. New models are promoted only if they outperform the baseline.

### 7. Cloud-Native Deployment (Kubernetes)
The entire stack is packaged as a Helm chart (`aria-system`), ready for deployment on any Kubernetes cluster (EKS, GKE, AKS) with auto-scaling (HPA) and zero-downtime rolling updates.

### 8. Unified Dashboard V3
A dark-mode React dashboard with 5 dedicated views: **Overview** (status grid), **Forecasting** (LSTM + Prophet charts), **Copilot** (RAG chat), **Live Stream** (Kafka events), and **MLOps** (drift & registry).

---

## 🚀 Quick Start

Get ARIA V3 running locally using Docker Compose.

### Prerequisites
- Docker & Docker Compose
- Git
- OpenAI API Key (for RAG Copilot)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/andre-luna/aria-system.git
   cd aria-system
   ```

2. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your OPENAI_API_KEY
   ```

3. **Start the full V3 infrastructure** *(requires 12GB+ RAM)*
   ```bash
   docker-compose up -d
   ```

4. **Initialize Data & Models**
   ```bash
   # Generate historical data
   docker-compose run --rm simulator python data/simulator/chiller_simulator.py --mode batch --days 30 --output data/processed/training_data.csv

   # Train anomaly detection model
   docker-compose run --rm backend python ml/training/train_with_mlflow.py --data-path data/processed/training_data.csv

   # Train LSTM forecasting model
   docker-compose run --rm backend python ml/training/train_lstm_forecaster.py --data-path data/processed/training_data.csv

   # Ingest RAG knowledge base
   docker-compose run --rm backend python rag/ingest/ingest_documents.py --docs-dir rag/knowledge_base/

   # Restart backend to load new models
   docker-compose restart backend
   ```

5. **Start the real-time Kafka simulator**
   ```bash
   docker-compose --profile simulator up simulator -d
   ```

6. **Access the interfaces**
   | Service | URL | Credentials |
   |---------|-----|-------------|
   | Dashboard React | http://localhost:3000 | — |
   | API Docs (Swagger) | http://localhost:8000/docs | — |
   | MLflow UI | http://localhost:5000 | — |
   | Airflow UI | http://localhost:8080 | admin / admin |
   | Grafana | http://localhost:3001 | admin / admin |
   | Prometheus | http://localhost:9090 | — |

For Kubernetes deployment instructions, see the [Helm Chart README](infra/helm/aria-system/README.md).

---

## 📚 Documentation

ARIA's design decisions are documented using Architecture Decision Records (ADRs).

- [ADR-001: V1 Architecture](docs/adr/adr-001-v1-architecture.md)
- [ADR-005: V2 Architecture Overview](docs/adr/adr-005-v2-architecture.md)
- [ADR-006: MLOps & Observability Stack](docs/adr/adr-006-v2-mlops-observability.md)
- [ADR-007: V3 Architecture (Kafka, RAG, LSTM)](docs/adr/adr-007-v3-architecture.md)
- [ADR-008: Kubernetes & Helm Deployment Strategy](docs/adr/adr-008-kubernetes-helm-strategy.md)

---

## 🗺️ Roadmap

ARIA is being developed in three strategic phases:

- [x] **V1:** Foundation, real-time ingestion, Isolation Forest anomaly detection, FastAPI serving, React dashboard.
- [x] **V2:** TimescaleDB, Prophet Forecasting + TTF, MLflow Model Registry, Apache Airflow DAGs, Drift Detection, Prometheus + Grafana.
- [x] **V3 (Current):** RAG/LLM integration for operational Q&A, Kubernetes (Helm), Kafka streaming, advanced LSTM models.

---

## 👨‍💻 Author

**André Leardine**  
*Mechanical Engineer transitioning to AI Engineering & MLOps.*  
Passionate about applying AI to solve complex industrial problems.

[LinkedIn](https://www.linkedin.com/in/andre-leardine/) • [GitHub](https://github.com/andre-luna)
