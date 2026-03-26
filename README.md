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

## 🏗️ Architecture (V1)

ARIA is designed as a modular, microservices-based architecture.

```mermaid
graph TD
    subgraph "Edge / Plant"
        S[NH3 Chiller Sensors] -->|High-frequency Telemetry| Sim[Data Simulator]
    end

    subgraph "ARIA Platform (Docker Compose)"
        Sim -->|POST /api/v1/ingest| API[FastAPI Backend]
        
        API <-->|Read/Write| DB[(PostgreSQL)]
        API <-->|Load Model| ML[ML Inference Service]
        
        UI[React Dashboard] <-->|REST / Polling| API
    end
    
    subgraph "Offline Training"
        DB -->|Extract| Train[Training Pipeline]
        Train -->|Export .pkl| ML
    end
```

### Tech Stack

- **Data Engineering:** Python, Pandas, SQLAlchemy, PostgreSQL (Designed for TimescaleDB migration)
- **Machine Learning:** Scikit-Learn (Isolation Forest), NumPy, custom feature engineering
- **Backend / Serving:** FastAPI, Pydantic (strict thermodynamic validation), Uvicorn
- **Frontend:** React 18, Vite, TailwindCSS, Recharts, TypeScript
- **DevOps / MLOps:** Docker Multi-stage builds, GitHub Actions (CI), Pytest

---

## ✨ Key Features

### 1. Physics-Informed Data Validation
Before any data hits the database or the ML model, it passes through strict Pydantic validators that enforce thermodynamic consistency (e.g., *Discharge pressure must always be higher than suction pressure*).

### 2. Real-Time ML Inference (< 50ms)
The backend implements a Singleton inference service that keeps the trained Isolation Forest model in memory. It engineers features on-the-fly (like compression ratio and temperature deltas) and scores anomalies in milliseconds.

### 3. Heuristic Fault Classification
When an anomaly is detected, ARIA doesn't just alert; it classifies the likely root cause (e.g., *Condenser Fouling*, *Refrigerant Leak*, *Bearing Wear*) based on multi-variate sensor patterns.

### 4. Enterprise-Grade API
Fully documented OpenAPI (Swagger) endpoints, structured JSON logging, connection pooling, and comprehensive error handling.

### 5. Operational Dashboard
A dark-mode, high-performance React dashboard that visualizes time-series data, highlights anomalous points, and provides a top-level view of plant health.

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

2. **Start the infrastructure**
   ```bash
   docker-compose up -d
   ```

3. **Generate data & train the model**
   ```bash
   # Generate 30 days of historical data
   docker-compose run --rm simulator python data/simulator/chiller_simulator.py --mode batch --days 30 --output data/processed/training_data.csv
   
   # Train the anomaly detection model
   docker-compose --profile training up model-trainer
   
   # Restart backend to load the new model
   docker-compose restart backend
   ```

4. **Start the real-time simulator**
   ```bash
   docker-compose --profile simulator up simulator -d
   ```

5. **Access the interfaces**
   - Dashboard: [http://localhost:3000](http://localhost:3000)
   - API Docs: [http://localhost:8000/docs](http://localhost:8000/docs)

For detailed setup instructions, see the [Setup Guide](docs/guides/setup.md).

---

## 📚 Documentation

ARIA's design decisions are documented using Architecture Decision Records (ADRs).

- [ADR-001: V1 Architecture](docs/adr/adr-001-v1-architecture.md)
- [ADR-002: Anomaly Detection Model](docs/adr/adr-002-anomaly-detection-model.md)
- [ADR-003: Storage Strategy](docs/adr/adr-003-storage-strategy.md)
- [ADR-004: API Framework](docs/adr/adr-004-api-framework.md)

---

## 🗺️ Roadmap

ARIA is being developed in three strategic phases:

- [x] **V1 (Current):** Foundation, real-time ingestion, Isolation Forest anomaly detection, FastAPI serving, React dashboard.
- [ ] **V2:** Forecasting (LSTM/Prophet), MLflow integration, TimescaleDB migration, Drift monitoring.
- [ ] **V3:** RAG/LLM integration for operational Q&A, Kubernetes deployment, Kafka streaming.

---

## 👨‍💻 Author

**André Leardine**  
*Mechanical Engineer transitioning to AI Engineering & MLOps.*  
Passionate about applying AI to solve complex industrial problems.

[LinkedIn](https://www.linkedin.com/in/andre-leardine/) • [GitHub](https://github.com/andre-luna)
