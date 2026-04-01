<div align="center">
  
# 🧊 ARIA Platform & Ops Copilot
**Autonomous Reliability & Intelligence Analytics**

[![CI Pipeline](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml/badge.svg)](https://github.com/andre-luna/aria-system/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/release/python-3110/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB.svg?logo=react)](https://reactjs.org/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5.svg?logo=kubernetes)](https://kubernetes.io/)
[![Kafka](https://img.shields.io/badge/Apache_Kafka-231F20.svg?logo=apachekafka)](https://kafka.apache.org/)

*An enterprise-grade, end-to-end AI platform for real-time anomaly detection, forecasting, and operational decision support in industrial NH₃ refrigeration systems.*

[Architecture](#architecture) • [The Evolution (V1-V4)](#the-evolution-v1--v4) • [Ops Copilot (V4)](#aria-ops-copilot-v4) • [Quick Start](#quick-start)

</div>

---

## 🎯 The Problem

Industrial refrigeration systems (specifically large-scale Ammonia/NH₃ chillers) are critical infrastructure in food processing, logistics, and manufacturing. When they fail, the costs are catastrophic: product loss, massive energy waste, and severe safety hazards.

Despite generating gigabytes of sensor data (pressure, temperature, current), **over 70% of this data is never used for predictive insights**. Maintenance is largely reactive or time-based, leading to unexpected downtime.

## 💡 The Solution: ARIA

**ARIA** is a production-ready platform that bridges the gap between raw industrial telemetry and actionable intelligence. It ingests high-frequency sensor data, applies Machine Learning for real-time anomaly detection and forecasting, and provides a unified operational dashboard with an AI Copilot.

This is not a Jupyter Notebook experiment. ARIA is built with a **production-first mindset**, featuring strict data validation, robust API design, containerized deployment, event streaming, and CI/CD pipelines.

---

## 🚀 The Evolution (V1 → V4)

ARIA was built iteratively, demonstrating a complete evolution from a foundational data pipeline to a cloud-native, multi-agent AI system.

### V1: Foundation & Analytics
- **Data Engineering:** Realistic NH₃ chiller simulator generating time-series data with injected faults (refrigerant leaks, condenser fouling, bearing wear).
- **Machine Learning:** Automated training pipeline using Isolation Forest for anomaly detection.
- **Serving:** FastAPI backend with strict Pydantic validation ensuring thermodynamic consistency.
- **Frontend:** React + Tailwind dashboard for real-time monitoring.

### V2: MLOps & Observability
- **Storage:** Migration to **TimescaleDB** with hypertables and continuous aggregates.
- **Forecasting:** Prophet-based time-series forecasting for Time-To-Failure (TTF) estimation.
- **MLOps:** Full **MLflow** integration for experiment tracking and model registry.
- **Orchestration:** **Apache Airflow** DAGs for data quality checks and automated retraining.
- **Observability:** **Prometheus** instrumentation and **Grafana** dashboards.
- **Drift Detection:** Automated data drift monitoring (KS Test + PSI).

### V3: Generative AI & Cloud-Native
- **Event Streaming:** **Apache Kafka** + Zookeeper for real-time event processing.
- **RAG / LLM:** LangChain + **pgvector** + OpenAI/Anthropic for operational Q&A grounded in technical manuals.
- **Advanced ML:** PyTorch Bidirectional LSTM with Attention for multivariate forecasting.
- **Infrastructure:** Complete **Kubernetes Helm Charts** for all services.

---

## 🧠 ARIA Ops Copilot (V4)

The crowning achievement of the platform. A multi-agent LLM orchestrator built on top of ARIA that acts as a senior engineering assistant. It transforms ARIA from a "monitoring tool" into an **active decision-support layer**.

- **Context Aggregation:** Merges real-time signals, historical data, and RAG documents into a unified context.
- **Risk Prioritization:** Calculates priority, urgency, and impact scores to rank events.
- **Multi-Agent Orchestration:** Sequential LLM agents (Triage, Technical, Documentation, Executive, Workflow) generating grounded insights.
- **Playbook Engine:** Recommends and tracks execution of standard operating procedures (SOPs).
- **Human-in-the-Loop:** Feedback system to accept, reject, or modify AI recommendations, driving continuous improvement.
- **Audit Trail:** Complete tracking of all system and human decisions for compliance and post-incident review.

---

## 🏗️ Architecture

```mermaid
graph TD
    subgraph "Data Layer"
        Sim[Chiller Simulator] -->|Kafka| Stream[Event Stream]
        Stream -->|Ingest| TSDB[(TimescaleDB)]
        Docs[Technical Manuals] -->|Embeddings| VDB[(pgvector)]
    end

    subgraph "ML & MLOps Layer"
        TSDB --> Airflow[Airflow Orchestrator]
        Airflow --> Train[Model Training]
        Train --> MLflow[MLflow Registry]
        MLflow --> Serve[Inference Service]
    end

    subgraph "ARIA Ops Copilot (V4)"
        Serve --> Context[Context Aggregator]
        VDB --> Context
        Context --> Risk[Risk Prioritization]
        Risk --> LLM[Multi-Agent Orchestrator]
        LLM --> Recs[Recommendation Engine]
        Recs --> Playbook[Playbook Engine]
    end

    subgraph "Presentation Layer"
        Recs --> UI[React Dashboard]
        Playbook --> UI
        UI --> Feedback[Human Feedback Loop]
        Feedback --> Audit[(Audit Log)]
    end
```

---

## 🛠️ Tech Stack

- **Languages:** Python 3.11, TypeScript, SQL
- **Data & Streaming:** PostgreSQL, TimescaleDB, pgvector, Apache Kafka, Zookeeper
- **Machine Learning:** Scikit-Learn, PyTorch, Prophet
- **MLOps & Orchestration:** MLflow, Apache Airflow, Evidently AI
- **Generative AI:** LangChain, Anthropic Claude 3.5 Sonnet, OpenAI GPT-4o
- **Backend:** FastAPI, SQLAlchemy, Pydantic
- **Frontend:** React, Vite, TailwindCSS, Recharts
- **DevOps & Observability:** Docker, Docker Compose, Kubernetes, Helm, Prometheus, Grafana

---

## 🚦 Quick Start (Local Development)

Get ARIA running locally using Docker Compose.

### Prerequisites
- Docker and Docker Compose
- Git
- (Optional) OpenAI or Anthropic API Key for V3/V4 features

### Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/andre-luna/aria-system.git
   cd aria-system
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env to add your OPENAI_API_KEY or ANTHROPIC_API_KEY
   ```

3. **Start the platform:**
   ```bash
   docker-compose up -d
   ```

4. **Access the services:**
   - **ARIA Ops Copilot Dashboard:** http://localhost:3000/copilot
   - **ARIA Core Dashboard:** http://localhost:3000
   - **FastAPI Docs:** http://localhost:8000/docs
   - **MLflow UI:** http://localhost:5000
   - **Airflow UI:** http://localhost:8080 (admin/admin)
   - **Grafana:** http://localhost:3001 (admin/admin)
   - **Prometheus:** http://localhost:9090

5. **Generate Data (Optional):**
   To start the simulator and generate real-time Kafka events:
   ```bash
   docker-compose --profile simulator up -d
   ```

---

## 📖 Documentation

Detailed Architecture Decision Records (ADRs) are available in the `docs/adr/` directory:
- [ADR-001: V1 Architecture](docs/adr/adr-001-v1-architecture.md)
- [ADR-005: V2 Architecture (TimescaleDB & MLOps)](docs/adr/adr-005-v2-architecture.md)
- [ADR-006: MLOps & Observability Stack](docs/adr/adr-006-v2-mlops-observability.md)
- [ADR-007: V3 Architecture (Kafka, RAG, Kubernetes)](docs/adr/adr-007-v3-architecture.md)
- [ADR-008: Kubernetes & Helm Deployment Strategy](docs/adr/adr-008-kubernetes-helm-strategy.md)
- [ADR-009: V4 ARIA Ops Copilot](docs/adr/adr-009-v4-ops-copilot.md)


---

## ✅ Implementation Status (as of April 2026)

This section documents what is currently working end-to-end, validated against the real API.

### Backend — FastAPI (`/docs`)

| Endpoint | Status | Description |
|---|---|---|
| `GET /health` | ✅ Working | DB connectivity + model load status |
| `POST /api/v1/ingest` | ✅ Working | Ingest sensor reading + anomaly detection |
| `GET /api/v1/dashboard` | ✅ Working | All chillers aggregated summary |
| `POST /api/v1/copilot/query` | ✅ Working | RAG-powered Q&A (V3) |
| `POST /api/v1/copilot/events/analyze` | ✅ Working | Trigger full V4 Copilot pipeline |
| `GET /api/v1/copilot/events` | ✅ Working | Prioritized event queue |
| `GET /api/v1/copilot/events/{id}` | ✅ Working | Full event detail + recommendations |
| `PATCH /api/v1/copilot/events/{id}/status` | ✅ Working | Event status update |
| `POST /api/v1/copilot/recommendations/{id}/feedback` | ✅ Working | Human feedback loop |
| `GET /api/v1/copilot/summary` | ✅ Working | Executive summary |
| `GET /api/v1/copilot/playbooks` | ✅ Working | Available playbooks list |
| `POST /api/v1/copilot/playbooks/execute` | ✅ Working | Start playbook execution |

### Key Fixes Applied (v4-backend-frontend-validation)

- **`DecisionLog.metadata` → `extra_metadata`** — Column named `metadata` conflicted with `SQLAlchemy Base.metadata`, causing silent ORM failures. Renamed in model, migration SQL, all services, and Pydantic schema.
- **`endpoints_v4` + `endpoints_v3` registered in `main.py`** — The V4 Ops Copilot router and V3 RAG/Kafka router were defined but never mounted on the application. Added `include_router` calls for both.
- **`react-router-dom` added to frontend** — `OpsCommandCenter` and `EventDetail` use `useNavigate`/`useParams` but the dependency was missing from `package.json`. Added `react-router-dom ^6.24.0`.
- **`App.tsx` rewritten with full routing** — Was a stub rendering only `Dashboard`. Now uses `BrowserRouter` + `Routes` with paths for `/copilot`, `/copilot/events/:eventId`, and `/copilot/executive`.
- **`services/api.ts` extended with V4 endpoints** — All Copilot endpoints now have a typed client method under `ariaApi.copilot.*`.
- **`types/api.ts` extended with V4 types** — Added `EventQueueResponse`, `EventDetailResponse`, `Recommendation`, `PlaybookDetailResponse`, `FeedbackSummary`, `ExecutiveSummaryResponse`, etc.
- **`useState<any>` → typed** in `ExecutiveDashboard.tsx` — `feedbackStats` typed as `FeedbackStats` interface.
- **`catch (e: any)` → `catch (err: unknown)`** in `OpsCommandCenter.tsx` — Strict-mode compatible error handling.

### Frontend Routes

| Route | Component | Status |
|---|---|---|
| `/` | `DashboardV3` (V1–V3 tabs) | ✅ Working |
| `/copilot` | `OpsCommandCenter` | ✅ Working |
| `/copilot/events/:eventId` | `EventDetail` | ✅ Working |
| `/copilot/executive` | `ExecutiveDashboard` | ✅ Working |

---

## 👨‍💻 Author

**André Leardine**  
*Mechanical Engineer transitioning to AI Engineering & MLOps.*  
Passionate about applying AI to solve complex industrial problems.

[LinkedIn](https://www.linkedin.com/in/andre-leardine/) • [GitHub](https://github.com/andre-luna)
