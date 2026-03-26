# ARIA Setup Guide

This guide explains how to run the ARIA platform locally for development and demonstration purposes.

## Prerequisites

- **Docker** and **Docker Compose** (v2+)
- **Python 3.11+** (if running scripts locally outside Docker)
- **Node.js 20+** (if running frontend locally outside Docker)
- **Git**

## Quick Start (Docker Compose)

The easiest way to run ARIA is using Docker Compose. This will spin up the PostgreSQL database, FastAPI backend, and React frontend.

1. **Clone the repository:**
   ```bash
   git clone https://github.com/andre-luna/aria-system.git
   cd aria-system
   ```

2. **Start the core services:**
   ```bash
   docker-compose up -d
   ```
   This starts:
   - PostgreSQL on port `5432`
   - FastAPI Backend on port `8000`
   - React Frontend on port `3000`

3. **Verify services are running:**
   - Frontend Dashboard: [http://localhost:3000](http://localhost:3000)
   - API Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
   - API Health Check: [http://localhost:8000/health](http://localhost:8000/health)

## Generating Data & Training the Model

By default, the database is empty and the ML model is not trained. You need to generate synthetic data and train the model.

### 1. Generate Training Data

Run the simulator in `batch` mode to generate historical data with injected faults:

```bash
# Create a virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt
pip install pandas scikit-learn numpy

# Generate 30 days of data
python data/simulator/chiller_simulator.py --mode batch --days 30 --output data/processed/training_data.csv
```

### 2. Train the Anomaly Detection Model

Train the Isolation Forest model using the generated data:

```bash
python ml/training/train_anomaly_detector.py \
  --data-path data/processed/training_data.csv \
  --model-output ml/models/isolation_forest_v1.pkl \
  --scaler-output ml/models/scaler_v1.pkl \
  --metrics-output ml/evaluation/metrics_v1.json
```

*Note: If you are using Docker, you can also run the training via the provided profile:*
```bash
docker-compose --profile training up model-trainer
```

### 3. Restart the Backend

The backend loads the model at startup. Restart it to load the newly trained model:

```bash
docker-compose restart backend
```

## Running the Real-Time Simulator

To see the dashboard update in real-time, start the simulator in `stream` mode. This will continuously send sensor readings to the API.

```bash
# Run locally
python data/simulator/chiller_simulator.py --mode stream --api-url http://localhost:8000 --interval 5
```

*Or via Docker Compose:*
```bash
docker-compose --profile simulator up simulator
```

## Local Development

If you want to develop without Docker:

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
# Edit .env to point DATABASE_URL to localhost
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Troubleshooting

- **Database connection fails:** Ensure PostgreSQL is fully started before the backend. Docker Compose handles this via healthchecks, but if running locally, wait a few seconds.
- **Model not loaded:** Check the backend logs (`docker-compose logs backend`). Ensure the `.pkl` files exist in `ml/models/`.
- **No data on dashboard:** Ensure the simulator is running in `stream` mode and successfully sending POST requests to `/api/v1/ingest`.
