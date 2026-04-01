"""
ARIA Ops Copilot — Recommendation Service & Playbook Engine (V4)
================================================================
Two services:

1. RecommendationService
   - Generates structured action recommendations for a given event
   - Uses fault signatures + causal insights to produce typed recommendations
   - Recommendations are deterministic (rule-based) and enriched by LLM later
   - Types: 'immediate' | 'investigate' | 'mitigate' | 'escalate'

2. PlaybookEngine
   - Selects the most appropriate playbook for a given fault type and severity
   - Manages playbook execution lifecycle (start, step progress, complete, abort)
   - Records step-level evidence and operator notes
   - Emits decision log entries for full auditability
"""

import logging
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple

from sqlalchemy.orm import Session

from app.models.copilot.models import (
    Recommendation, Playbook, PlaybookExecution,
    PlaybookStep, PlaybookStepLog, DecisionLog, CopilotEvent
)
from app.services.copilot.context_aggregator import OperationalContext
from app.services.copilot.decision_engine import CausalInsightResult, PriorityResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain Knowledge: Recommendation Templates per Fault Type
# ---------------------------------------------------------------------------
RECOMMENDATION_TEMPLATES: Dict[str, List[Dict[str, Any]]] = {
    "refrigerant_leak": [
        {
            "rec_type": "immediate",
            "action_text": "Restrict access to the machine room and activate emergency ventilation immediately.",
            "rationale": "NH3 refrigerant leaks are a safety hazard. Concentrations above 25 ppm are harmful; above 300 ppm are life-threatening.",
            "risk_if_ignored": "Operator exposure to toxic NH3 gas. Potential for explosive atmosphere if concentration exceeds LEL (15%).",
            "confidence_base": 0.95,
        },
        {
            "rec_type": "investigate",
            "action_text": "Use a portable NH3 leak detector to locate the leak source: shaft seal, relief valve, flange connections, or evaporator coils.",
            "rationale": "Identifying the leak source is required before any repair action. Different sources have different repair procedures and urgency levels.",
            "risk_if_ignored": "Continued refrigerant loss will reduce system capacity and may lead to complete shutdown.",
            "confidence_base": 0.90,
        },
        {
            "rec_type": "mitigate",
            "action_text": "If leak source is identified and minor: isolate the affected circuit and reduce system load. If major: initiate controlled system shutdown.",
            "rationale": "Isolation prevents further refrigerant loss while maintaining partial cooling capacity. Full shutdown is required for major leaks.",
            "risk_if_ignored": "Uncontrolled refrigerant loss may damage compressor due to liquid slugging.",
            "confidence_base": 0.85,
        },
        {
            "rec_type": "escalate",
            "action_text": "Notify maintenance team and safety officer immediately. If NH3 concentration exceeds 25 ppm, activate emergency response protocol.",
            "rationale": "NH3 leaks require multi-disciplinary response: maintenance for repair, safety for personnel protection, management for operational impact assessment.",
            "risk_if_ignored": "Regulatory non-compliance and potential liability for personnel injury.",
            "confidence_base": 0.92,
        },
    ],
    "condenser_fouling": [
        {
            "rec_type": "investigate",
            "action_text": "Calculate condenser approach temperature (condensing temp - cooling water outlet temp). Values above 3°C confirm fouling.",
            "rationale": "Approach temperature is the definitive diagnostic metric for condenser fouling. It isolates fouling from other causes of high discharge pressure.",
            "risk_if_ignored": "Misdiagnosis may lead to unnecessary interventions (e.g., refrigerant overcharge).",
            "confidence_base": 0.88,
        },
        {
            "rec_type": "mitigate",
            "action_text": "Schedule condenser tube cleaning (mechanical brushing or chemical cleaning). Verify cooling water treatment program.",
            "rationale": "Fouling increases compression ratio and compressor power consumption by 10-25%. Cleaning restores design efficiency.",
            "risk_if_ignored": "Continued fouling will increase energy consumption and may lead to high-pressure safety trip.",
            "confidence_base": 0.85,
        },
        {
            "rec_type": "immediate",
            "action_text": "Verify cooling water flow rate and inlet temperature. Ensure strainer is not blocked.",
            "rationale": "Low water flow or high inlet temperature can produce the same symptoms as fouling. Ruling these out avoids unnecessary cleaning.",
            "risk_if_ignored": "Misdiagnosis wastes maintenance resources.",
            "confidence_base": 0.80,
        },
    ],
    "bearing_wear": [
        {
            "rec_type": "immediate",
            "action_text": "Reduce compressor load to 70% capacity and monitor current and oil pressure trends closely.",
            "rationale": "Reducing load decreases bearing stress and extends safe operating time until planned maintenance can be scheduled.",
            "risk_if_ignored": "Continued full-load operation with worn bearings risks catastrophic compressor failure.",
            "confidence_base": 0.90,
        },
        {
            "rec_type": "investigate",
            "action_text": "Check oil pressure and oil quality. Inspect oil filter for metallic particles. Perform vibration analysis if equipment is available.",
            "rationale": "Metallic particles in oil confirm bearing wear. Vibration analysis quantifies the severity and helps predict remaining useful life.",
            "risk_if_ignored": "Without severity assessment, it is impossible to determine whether immediate shutdown is required.",
            "confidence_base": 0.88,
        },
        {
            "rec_type": "escalate",
            "action_text": "Schedule compressor bearing inspection and replacement within 48-72 hours. Prepare backup chiller for switchover.",
            "rationale": "Bearing wear is a progressive failure. Early scheduling prevents unplanned downtime and allows controlled switchover to backup.",
            "risk_if_ignored": "Unplanned compressor failure will cause extended downtime and potential damage to other components.",
            "confidence_base": 0.85,
        },
    ],
    "unknown": [
        {
            "rec_type": "investigate",
            "action_text": "Perform a systematic physical inspection of the chiller: visual check, auditory inspection for unusual sounds, and review of all sensor readings against baseline.",
            "rationale": "Unclassified anomalies require manual investigation to identify the root cause before any corrective action.",
            "risk_if_ignored": "Ignoring an unclassified anomaly may allow a developing fault to escalate to a more severe condition.",
            "confidence_base": 0.70,
        },
        {
            "rec_type": "mitigate",
            "action_text": "Increase monitoring frequency for this chiller to every 5 minutes. Set alert thresholds 10% tighter than normal.",
            "rationale": "Enhanced monitoring ensures early detection of any further deviation while the root cause is being investigated.",
            "risk_if_ignored": "Without enhanced monitoring, a developing fault may not be detected in time to prevent equipment damage.",
            "confidence_base": 0.75,
        },
    ],
}

# Fallback for fault types not in templates
DEFAULT_RECOMMENDATIONS = RECOMMENDATION_TEMPLATES["unknown"]


# ---------------------------------------------------------------------------
# Recommendation Service
# ---------------------------------------------------------------------------
class RecommendationService:
    """
    Generates structured, grounded recommendations for a copilot event.
    Recommendations are stored in the database and later enriched by the LLM Orchestrator.
    """

    def __init__(self, db: Session):
        self.db = db

    def generate_recommendations(
        self,
        event: CopilotEvent,
        context: OperationalContext,
        causal_insight: CausalInsightResult,
        priority: PriorityResult,
        rag_documents: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Recommendation]:
        """
        Generates and persists recommendations for the given event.
        """
        fault_type = causal_insight.top_hypothesis.fault_type
        templates = RECOMMENDATION_TEMPLATES.get(fault_type, DEFAULT_RECOMMENDATIONS)

        # Adjust confidence based on causal insight confidence
        hypothesis_confidence = causal_insight.top_hypothesis.confidence

        # Build grounding sources from RAG documents
        grounding_sources = []
        if rag_documents:
            for doc in rag_documents[:3]:
                grounding_sources.append({
                    "document_name": doc.get("document_name", "Unknown"),
                    "chunk_text": doc.get("chunk_text", "")[:300],
                    "relevance_score": doc.get("relevance_score", 0.0),
                })

        # Add causal evidence as grounding
        for evidence in causal_insight.top_hypothesis.supporting_evidence[:3]:
            grounding_sources.append({
                "document_name": "ARIA Sensor Analysis",
                "chunk_text": evidence,
                "relevance_score": 1.0,
            })

        recommendations = []
        for template in templates:
            adjusted_confidence = min(1.0, template["confidence_base"] * hypothesis_confidence * 1.1)

            rec = Recommendation(
                event_id=event.id,
                rec_type=template["rec_type"],
                action_text=template["action_text"],
                rationale=template["rationale"],
                risk_if_ignored=template.get("risk_if_ignored"),
                confidence_score=round(adjusted_confidence, 3),
                grounding_sources=grounding_sources if grounding_sources else None,
                status="pending",
                generated_by="recommendation_service_v4",
                model_version="1.0",
            )
            self.db.add(rec)
            recommendations.append(rec)

        self.db.flush()
        logger.info(f"Generated {len(recommendations)} recommendations for event {event.id}")
        return recommendations


# ---------------------------------------------------------------------------
# Playbook Engine
# ---------------------------------------------------------------------------
class PlaybookEngine:
    """
    Manages playbook selection, execution lifecycle, and step-level tracking.
    """

    def __init__(self, db: Session):
        self.db = db

    def select_playbook(self, fault_type: str, severity: str) -> Optional[Playbook]:
        """
        Selects the most appropriate active playbook for the given fault type and severity.
        Matches on fault_types array first, then falls back to 'General Anomaly Triage'.
        """
        # Try exact fault type match
        playbooks = self.db.query(Playbook).filter(
            Playbook.is_active == True,
            Playbook.fault_types.any(fault_type)
        ).all()

        if playbooks:
            # Prefer playbooks that also match severity
            for pb in playbooks:
                if pb.severity_levels and severity in pb.severity_levels:
                    return pb
            return playbooks[0]

        # Fallback to General Anomaly Triage
        fallback = self.db.query(Playbook).filter(
            Playbook.name == "General Anomaly Triage",
            Playbook.is_active == True
        ).first()

        return fallback

    def start_execution(
        self,
        event: CopilotEvent,
        playbook: Playbook,
        triggered_by: str = "operator",
    ) -> PlaybookExecution:
        """
        Creates a new PlaybookExecution and initializes step logs for all steps.
        """
        execution = PlaybookExecution(
            event_id=event.id,
            playbook_id=playbook.id,
            triggered_by=triggered_by,
            status="in_progress",
            current_step=1,
        )
        self.db.add(execution)
        self.db.flush()

        # Initialize step logs for all steps
        for step in playbook.steps:
            step_log = PlaybookStepLog(
                execution_id=execution.id,
                step_id=step.id,
                step_order=step.step_order,
                status="pending",
            )
            self.db.add(step_log)

        # Audit log
        self._log_decision(
            event_id=event.id,
            entity_type="playbook_execution",
            entity_id=execution.id,
            action="playbook_started",
            actor=triggered_by,
            new_state="in_progress",
            metadata={"playbook_name": playbook.name, "playbook_id": str(playbook.id)},
        )

        self.db.flush()
        logger.info(f"Started playbook execution {execution.id} for event {event.id}")
        return execution

    def advance_step(
        self,
        execution_id: str,
        step_order: int,
        status: str,
        evidence_text: Optional[str] = None,
        operator_notes: Optional[str] = None,
        completed_by: Optional[str] = None,
    ) -> Tuple[PlaybookExecution, PlaybookStepLog]:
        """
        Updates a step log and advances the execution to the next step.
        """
        execution = self.db.query(PlaybookExecution).filter(
            PlaybookExecution.id == execution_id
        ).first()

        if not execution:
            raise ValueError(f"Execution {execution_id} not found")

        step_log = self.db.query(PlaybookStepLog).filter(
            PlaybookStepLog.execution_id == execution_id,
            PlaybookStepLog.step_order == step_order,
        ).first()

        if not step_log:
            raise ValueError(f"Step {step_order} not found in execution {execution_id}")

        # Update step log
        step_log.status = status
        step_log.evidence_text = evidence_text
        step_log.operator_notes = operator_notes
        step_log.completed_by = completed_by
        step_log.completed_at = datetime.utcnow()

        # Advance execution current_step
        playbook = self.db.query(Playbook).filter(Playbook.id == execution.playbook_id).first()
        total_steps = len(playbook.steps) if playbook else 0

        if step_order >= total_steps:
            # All steps done
            execution.status = "completed"
            execution.completed_at = datetime.utcnow()
            self._log_decision(
                event_id=execution.event_id,
                entity_type="playbook_execution",
                entity_id=execution.id,
                action="playbook_completed",
                actor=completed_by or "operator",
                previous_state="in_progress",
                new_state="completed",
            )
        else:
            execution.current_step = step_order + 1

        self.db.flush()
        return execution, step_log

    def abort_execution(
        self,
        execution_id: str,
        reason: str,
        actor: str = "operator",
    ) -> PlaybookExecution:
        """Aborts a running playbook execution."""
        execution = self.db.query(PlaybookExecution).filter(
            PlaybookExecution.id == execution_id
        ).first()

        if not execution:
            raise ValueError(f"Execution {execution_id} not found")

        execution.status = "aborted"
        execution.completion_notes = reason
        execution.completed_at = datetime.utcnow()

        self._log_decision(
            event_id=execution.event_id,
            entity_type="playbook_execution",
            entity_id=execution.id,
            action="playbook_aborted",
            actor=actor,
            previous_state="in_progress",
            new_state="aborted",
            metadata={"reason": reason},
        )

        self.db.flush()
        return execution

    def _log_decision(
        self,
        entity_type: str,
        entity_id,
        action: str,
        event_id=None,
        actor: Optional[str] = None,
        previous_state: Optional[str] = None,
        new_state: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Creates a DecisionLog entry for auditability."""
        log = DecisionLog(
            event_id=event_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            previous_state=previous_state,
            new_state=new_state,
            extra_metadata=metadata,
        )
        self.db.add(log)
