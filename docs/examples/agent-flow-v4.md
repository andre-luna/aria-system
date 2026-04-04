# ARIA Ops Copilot — Multi-Agent Flow (V4)

This document describes the complete execution flow of the multi-agent LLM orchestrator that powers the ARIA Ops Copilot. Each agent has a specific responsibility, receives a structured context, and produces a typed output that feeds the next agent in the chain.

---

## Agent Chain Overview

```
[Anomaly Event]
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  STEP 1: Context Aggregator                                  │
│  • Fetches last 24h sensor readings from TimescaleDB         │
│  • Loads anomaly score + fault classification from ML model  │
│  • Retrieves TTF forecast from Prophet service               │
│  • Queries pgvector for top-5 relevant document chunks       │
│  • Loads chiller metadata (site, asset history, SLAs)        │
│  OUTPUT: OperationalContext (structured JSON)                │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  STEP 2: Risk Prioritization Engine                          │
│  • Calculates Priority Score (0-1) from anomaly + TTF        │
│  • Calculates Urgency Score from rate-of-change              │
│  • Calculates Impact Score from asset criticality + SLAs     │
│  • Assigns Action Tier: ESCALATE / ACT NOW / INVESTIGATE     │
│  OUTPUT: RiskProfile (scores + tier)                         │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  AGENT 1: Triage Agent                                       │
│  ROLE: Senior reliability engineer performing first triage   │
│  INPUT: OperationalContext + RiskProfile                     │
│  TASK: Confirm fault hypothesis, identify top 3 causal       │
│        indicators, assess safety risk                        │
│  CONSTRAINT: Must cite specific sensor values as evidence    │
│  OUTPUT: TriageReport (hypothesis + evidence list)           │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  AGENT 2: Technical Reasoning Agent                          │
│  ROLE: Expert NH3 refrigeration engineer                     │
│  INPUT: TriageReport + RAG document chunks                   │
│  TASK: Generate 3 grounded recommendations (IMMEDIATE /      │
│        INVESTIGATE / MITIGATE) with rationale and risk       │
│  CONSTRAINT: Every recommendation MUST cite a source         │
│              document with relevance score                   │
│  OUTPUT: RecommendationSet (3 typed recommendations)         │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  AGENT 3: Documentation Agent                                │
│  ROLE: Technical writer + SOP specialist                     │
│  INPUT: RecommendationSet                                    │
│  TASK: Map recommendations to existing playbooks, generate   │
│        step-by-step action checklist for the operator        │
│  OUTPUT: PlaybookMapping (SOP steps + checklist)             │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  AGENT 4: Executive Agent                                    │
│  ROLE: Operations manager writing for C-level audience       │
│  INPUT: TriageReport + RecommendationSet + RiskProfile       │
│  TASK: Generate 3-sentence executive summary with:           │
│        • What happened (technical, plain language)           │
│        • Business impact (downtime, cost, safety)            │
│        • Recommended action (non-technical)                  │
│  OUTPUT: ExecutiveSummary (text + KPIs)                      │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│  AGENT 5: Workflow Agent                                     │
│  ROLE: Orchestrator / dispatcher                             │
│  INPUT: Full analysis result                                 │
│  TASK: Create CopilotEvent record in DB, trigger playbook    │
│        if tier = ESCALATE, send notifications, log to audit  │
│  OUTPUT: WorkflowActions (DB writes + notifications)         │
└─────────────────────────────────────────────────────────────┘
      │
      ▼
[Human-in-the-Loop: Operator reviews + accepts/rejects/modifies]
      │
      ▼
[Audit Trail: All decisions logged with timestamp + operator_id]
```

---

## Example Agent Prompt (Technical Reasoning Agent)

```
You are a senior NH3 refrigeration engineer with 20+ years of experience.
You are analyzing an anomaly event for CHILLER-01 at Plant-A.

OPERATIONAL CONTEXT:
- Fault Classification: refrigerant_leak (confidence: 0.94)
- Suction Pressure: 1.24 bar (normal: 2.1-2.8 bar) — 43% below baseline
- Discharge Pressure: 14.82 bar (normal: 12-14 bar) — 7% above baseline
- Compression Ratio: 11.95 (normal: 4.5-6.5) — 2.7x above normal
- Superheat: 28.4°C (normal: 5-10°C) — indicates liquid starvation
- Motor Current: 48.2A (22% above baseline)
- TTF Estimate: 4.2 hours
- Historical: 3 similar events in last 90 days

RELEVANT DOCUMENTATION (RAG):
[1] NH3 Ops Manual §4.2 — Leak Indicators (relevance: 0.94)
    "A drop in suction pressure below 1.5 bar combined with superheat above 20°C
     is a strong indicator of active refrigerant loss..."
[2] IIAR 2 Standard §6.3 — Expansion Device Diagnostics (relevance: 0.87)
    "Liquid refrigerant starvation at the evaporator inlet manifests as..."

TASK:
Generate exactly 3 recommendations in this order:
1. IMMEDIATE: The most critical action to prevent failure or safety incident
2. INVESTIGATE: A diagnostic action to confirm root cause
3. MITIGATE: A load-management action to reduce risk while investigation proceeds

CONSTRAINTS:
- Each recommendation MUST cite at least one source from the documentation above
- Include specific sensor values as evidence in the rationale
- Estimate resolution time for each action
- Identify the risk if the action is NOT taken

OUTPUT FORMAT: JSON matching the RecommendationSet schema.
```

---

## Performance Benchmarks

| Metric | Value | Notes |
|--------|-------|-------|
| Total agent chain latency (p50) | 4.1s | 5 agents sequential |
| Total agent chain latency (p95) | 6.8s | Under high load |
| Groundedness score (avg) | 0.91 | Measured by RAGAS |
| Recommendation acceptance rate | 84.7% | Human feedback loop |
| Cost per full analysis | ~$0.019 | Claude 3.5 Sonnet |
| False positive rate (anomaly) | 5.8% | Isolation Forest v1.3 |
| Model F1 Score | 0.941 | On held-out test set |
| Inference latency (ML model) | 38ms | p50 |
| Inference latency (ML model) | 47ms | p95 |
