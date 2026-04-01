# ADR-009: ARIA Ops Copilot (V4) Architecture

## Status
Accepted

## Context
ARIA has evolved through three major phases:
- **V1**: Foundation, real-time ingestion, anomaly detection (Isolation Forest).
- **V2**: MLOps maturity, forecasting (Prophet), drift monitoring, Airflow orchestration.
- **V3**: Generative AI (RAG), event streaming (Kafka), advanced forecasting (BiLSTM), Kubernetes deployment.

The next logical step (V4) is to elevate the platform from a predictive intelligence tool to an **AI operations intelligence and enterprise decision support system**. Operators and engineers need more than just anomaly alerts and forecasts; they need prioritized risks, recommended actions, causal explanations, and guided playbooks.

We need to build the **ARIA Ops Copilot**, a decision-support layer built on top of the ARIA platform. It must combine anomaly detection, forecasting, operational context, RAG-based technical knowledge, and LLM-assisted reasoning to prioritize incidents, recommend actions, trigger playbooks, and generate executive summaries with auditability and human feedback in the loop.

## Decision
We will implement the ARIA Ops Copilot as an integrated set of services within the existing `aria-system` repository, leveraging the V3 infrastructure (TimescaleDB, pgvector, Kafka, FastAPI, React).

The architecture will consist of the following macro-components:

1. **Context Aggregator**: Consolidates signals from the ARIA Core (anomalies, forecasts), asset metadata, incident history, and relevant documents via RAG.
2. **Decision Engine**: Calculates risk scores, impact scores, urgency, and prioritizes events. Generates probable hypotheses and initial recommendations.
3. **LLM Orchestrator (Multi-agent)**: Uses LLMs with grounding to explain, summarize, compare hypotheses, and generate technical/executive responses.
4. **Playbook Engine**: Triggers appropriate playbooks, organizes checklists, controls states, and collects evidence.
5. **Human Feedback & Audit Layer**: Captures human acceptance/rejection of recommendations, user comments, decision trails, and labels for future improvement.
6. **Experience Layer (Frontend)**: Provides the Ops Command Center, Event Detail view, Playbook Center, Executive Dashboard, and Audit Console.

### Data Model Additions
We will introduce new entities to support the Copilot:
- `CopilotEvent`: Represents a prioritized operational event requiring attention.
- `Recommendation`: An AI-generated suggested action linked to an event.
- `Playbook`: A structured procedure or checklist.
- `PlaybookExecution`: An instance of a playbook being executed for an event.
- `Feedback`: Human evaluation of a recommendation.
- `DecisionLog`: Audit trail of actions taken.

### Technology Stack
- **Backend**: FastAPI (extending existing backend), Pydantic, SQLAlchemy.
- **AI/Orchestration**: LangChain (extending V3 RAG), OpenAI/Anthropic APIs.
- **Database**: TimescaleDB (relational data), pgvector (document embeddings).
- **Frontend**: React, TailwindCSS, Recharts (extending existing frontend).

## Consequences

### Positive
- **Elevated Value**: Transforms ARIA from a monitoring tool into an active decision-support system.
- **Reduced Triage Time**: Operators get prioritized, explained events instead of raw alerts.
- **Knowledge Retention**: Captures human feedback and decision-making processes, creating a valuable dataset for future model training.
- **Executive Visibility**: Automated summaries bridge the gap between operations and leadership.
- **Architectural Cohesion**: Builds naturally on top of V1-V3 without requiring a complete rewrite.

### Negative / Risks
- **Complexity**: Introduces multi-agent orchestration and complex state management for playbooks.
- **LLM Dependency**: Relies heavily on LLM availability and quality. Mitigation: Strict grounding, structured output schemas, and human-in-the-loop requirements for critical actions.
- **Data Model Expansion**: Requires careful migration and management of new relational tables alongside existing time-series data.
