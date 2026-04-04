# ARIA API — Payload Examples

This document provides concrete request/response examples for each major endpoint of the ARIA Platform API. All examples use real data from the NH₃ chiller simulation.

---

## V1: Sensor Ingestion & Anomaly Detection

### `POST /api/v1/readings` — Ingest Sensor Reading

**Request:**
```json
{
  "chiller_id": "CHILLER-01",
  "site_id": "plant-a",
  "timestamp": "2025-04-04T14:32:01Z",
  "suction_pressure_bar": 1.24,
  "discharge_pressure_bar": 14.82,
  "suction_temp_c": -18.4,
  "discharge_temp_c": 94.2,
  "motor_current_a": 48.2,
  "oil_pressure_bar": 3.1,
  "vibration_mm_s": 2.8,
  "ambient_temp_c": 28.5
}
```

**Response (200 OK):**
```json
{
  "reading_id": "rdg_01HXYZ789ABC",
  "chiller_id": "CHILLER-01",
  "timestamp": "2025-04-04T14:32:01Z",
  "anomaly_score": 0.847,
  "is_anomaly": true,
  "confidence": 0.94,
  "fault_classification": "refrigerant_leak",
  "features_engineered": {
    "compression_ratio": 11.95,
    "superheat_c": 28.4,
    "delta_pressure_bar": 13.58,
    "cop_estimate": 1.82
  },
  "inference_latency_ms": 38
}
```

**Validation Error (422) — Physics Constraint Violated:**
```json
{
  "detail": [
    {
      "loc": ["body", "discharge_pressure_bar"],
      "msg": "Discharge pressure (1.2 bar) must be greater than suction pressure (14.8 bar). Thermodynamic constraint violated.",
      "type": "value_error"
    }
  ]
}
```

---

## V2: Forecasting & Drift Monitoring

### `GET /api/v2/forecast/{chiller_id}` — Get TTF Forecast

**Response (200 OK):**
```json
{
  "chiller_id": "CHILLER-01",
  "forecast_horizon_hours": 24,
  "time_to_failure_estimate_hours": 4.2,
  "confidence_interval": {
    "lower_hours": 2.8,
    "upper_hours": 6.1
  },
  "fault_probability_by_type": {
    "refrigerant_leak": 0.78,
    "condenser_fouling": 0.12,
    "bearing_wear": 0.07,
    "normal": 0.03
  },
  "forecast_points": [
    {"timestamp": "2025-04-04T15:00:00Z", "suction_pressure_bar": 1.08, "anomaly_score_forecast": 0.91},
    {"timestamp": "2025-04-04T16:00:00Z", "suction_pressure_bar": 0.94, "anomaly_score_forecast": 0.97},
    {"timestamp": "2025-04-04T17:00:00Z", "suction_pressure_bar": 0.81, "anomaly_score_forecast": 0.99}
  ],
  "model_version": "prophet_v2.1.0",
  "generated_at": "2025-04-04T14:32:01Z"
}
```

### `GET /api/v2/drift/status` — Get Drift Report

**Response (200 OK):**
```json
{
  "report_id": "drift_20250404_1430",
  "overall_drift_score": 0.23,
  "drift_detected": false,
  "retrain_threshold": 0.25,
  "retrain_triggered": false,
  "features": [
    {
      "feature": "suction_pressure_bar",
      "ks_statistic": 0.78,
      "ks_pvalue": 0.001,
      "psi_score": 0.31,
      "drift_detected": true,
      "severity": "high"
    },
    {
      "feature": "compression_ratio",
      "ks_statistic": 0.65,
      "ks_pvalue": 0.008,
      "psi_score": 0.22,
      "drift_detected": true,
      "severity": "medium"
    },
    {
      "feature": "motor_current_a",
      "ks_statistic": 0.18,
      "ks_pvalue": 0.42,
      "psi_score": 0.04,
      "drift_detected": false,
      "severity": "none"
    }
  ],
  "recommendation": "Monitor closely. Drift score approaching threshold. Schedule retraining within 24h."
}
```

---

## V3: RAG Q&A Copilot

### `POST /api/v3/rag/query` — Ask Operational Question

**Request:**
```json
{
  "question": "What are the safety procedures for an NH3 refrigerant leak in a chiller room?",
  "chiller_id": "CHILLER-01",
  "context_window": 5
}
```

**Response (200 OK):**
```json
{
  "answer": "In the event of an NH3 refrigerant leak, immediately: (1) Activate the emergency ventilation system to dilute concentration below 25 ppm TLV-TWA. (2) Evacuate non-essential personnel from the machine room. (3) Don full PPE including SCBA before entering. (4) Isolate the affected chiller using the emergency shutoff valve. (5) Contact the emergency response team if concentration exceeds 300 ppm IDLH.",
  "sources": [
    {
      "document": "nh3_chiller_operations_manual.md",
      "section": "§7.1 — Emergency Procedures: Refrigerant Leak",
      "relevance_score": 0.94,
      "chunk_id": "doc_chunk_142"
    },
    {
      "document": "nh3_chiller_operations_manual.md",
      "section": "§3.2 — Safety Equipment Requirements",
      "relevance_score": 0.87,
      "chunk_id": "doc_chunk_031"
    }
  ],
  "groundedness_score": 0.96,
  "latency_ms": 1240,
  "model": "claude-3-5-sonnet-20241022"
}
```

---

## V4: Ops Copilot — Multi-Agent Analysis

### `POST /api/v4/copilot/analyze/{event_id}` — Trigger AI Analysis

**Response (200 OK):**
```json
{
  "event_id": "evt_01HXYZ123DEF",
  "chiller_id": "CHILLER-01",
  "analysis_id": "analysis_20250404_143201",
  "priority_score": 0.94,
  "urgency_score": 0.91,
  "impact_score": 0.87,
  "action_tier": "ESCALATE",
  "top_hypothesis": "refrigerant_leak",
  "causal_insights": [
    {
      "hypothesis": "refrigerant_leak",
      "confidence": 0.94,
      "evidence": [
        "Suction pressure 43% below baseline (1.24 bar vs 2.1-2.8 bar normal)",
        "Compression ratio 12.0 is 2.7x above normal range (4.5-6.5)",
        "Superheat 28.4°C vs 5-10°C normal indicates liquid starvation"
      ]
    }
  ],
  "recommendations": [
    {
      "id": "rec_001",
      "type": "IMMEDIATE",
      "action": "Initiate emergency NH3 leak inspection protocol on CHILLER-01",
      "rationale": "Multiple thermodynamic indicators confirm active refrigerant loss. Immediate inspection required to prevent uncontrolled NH3 release.",
      "confidence": 0.94,
      "risk_if_ignored": "Uncontrolled NH3 release. Estimated downtime: 8-24h. Safety hazard to personnel.",
      "sources": [
        {"document": "NH3 Ops Manual §4.2", "relevance": 0.94}
      ],
      "estimated_resolution_hours": 2.0,
      "status": "pending_feedback"
    },
    {
      "id": "rec_002",
      "type": "INVESTIGATE",
      "action": "Inspect expansion valve and liquid line sight glass for NH3 level",
      "rationale": "High superheat combined with low suction pressure suggests liquid refrigerant starvation at evaporator inlet.",
      "confidence": 0.81,
      "sources": [
        {"document": "IIAR 2 Standard §6.3", "relevance": 0.87}
      ],
      "status": "pending_feedback"
    },
    {
      "id": "rec_003",
      "type": "MITIGATE",
      "action": "Reduce compressor load to 60% and activate standby CHILLER-02",
      "rationale": "Motor current at 48.2A (22% above baseline) indicates compressor overload.",
      "confidence": 0.76,
      "status": "pending_feedback"
    }
  ],
  "agent_chain": [
    {"agent": "TriageAgent", "status": "completed", "latency_ms": 312},
    {"agent": "TechnicalReasoningAgent", "status": "completed", "latency_ms": 1840},
    {"agent": "DocumentationAgent", "status": "completed", "latency_ms": 920},
    {"agent": "ExecutiveAgent", "status": "completed", "latency_ms": 780},
    {"agent": "WorkflowAgent", "status": "completed", "latency_ms": 410}
  ],
  "total_latency_ms": 4262,
  "tokens_used": 3847,
  "cost_usd": 0.0192
}
```

### `POST /api/v4/copilot/feedback` — Submit Human Feedback

**Request:**
```json
{
  "recommendation_id": "rec_001",
  "feedback_type": "accepted",
  "operator_id": "op_andre_leardine",
  "notes": "Confirmed leak at expansion valve. Initiating SOP-NH3-001.",
  "actual_fault": "refrigerant_leak"
}
```

**Response (200 OK):**
```json
{
  "feedback_id": "fbk_01HXYZ456GHI",
  "recommendation_id": "rec_001",
  "feedback_type": "accepted",
  "model_accuracy_update": {
    "prediction": "refrigerant_leak",
    "actual": "refrigerant_leak",
    "correct": true
  },
  "cumulative_acceptance_rate": 0.847,
  "message": "Feedback recorded. Model performance metrics updated."
}
```
