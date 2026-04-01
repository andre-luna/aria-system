"""
ARIA Ops Copilot — Executive Summary Service & Feedback/Audit Service (V4)
===========================================================================

1. ExecutiveSummaryService
   - Generates shift/day/week operational summaries for management
   - Aggregates event statistics, top risks, and key actions
   - Uses LLM to generate narrative text grounded in real data
   - Produces structured output with metrics + prose

2. FeedbackService
   - Records human acceptance/rejection of AI recommendations
   - Calculates acceptance rate and usefulness metrics
   - Provides feedback summaries per event and globally

3. AuditService
   - Queries the decision_logs table for full audit trails
   - Provides event-level and system-level audit views
   - Supports compliance and post-incident review workflows
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import text, func

from app.models.copilot.models import (
    CopilotEvent, Recommendation, Feedback, DecisionLog, PlaybookExecution
)
from app.schemas.copilot.schemas import (
    ExecutiveSummaryResponse, RiskItem, FeedbackCreate,
    FeedbackResponse, FeedbackSummary, DecisionLogResponse
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Executive Summary Service
# ---------------------------------------------------------------------------
class ExecutiveSummaryService:
    """
    Generates operational summaries for management reporting.
    Combines quantitative metrics with LLM-generated narrative.
    """

    PERIOD_HOURS = {"shift": 8, "day": 24, "week": 168}

    def __init__(self, db: Session, llm_orchestrator=None):
        self.db = db
        self.llm = llm_orchestrator

    def generate(self, period: str = "shift", include_resolved: bool = False) -> ExecutiveSummaryResponse:
        """
        Generates a summary for the specified period.
        """
        hours = self.PERIOD_HOURS.get(period, 8)
        since = datetime.utcnow() - timedelta(hours=hours)

        # --- Fetch events in period ---
        query = self.db.query(CopilotEvent).filter(CopilotEvent.created_at >= since)
        if not include_resolved:
            query = query.filter(CopilotEvent.status != "resolved")
        events = query.order_by(CopilotEvent.priority_score.desc()).all()

        total = len(events)
        open_count = sum(1 for e in events if e.status == "open")
        critical_count = sum(1 for e in events if e.severity == "critical")
        resolved_count = sum(1 for e in events if e.status == "resolved")

        # --- Top risks (top 5 by priority score) ---
        top_risks = [
            RiskItem(
                chiller_id=e.chiller_id,
                fault_type=e.fault_type,
                severity=e.severity,
                priority_score=round(e.priority_score, 3),
                top_hypothesis=e.top_hypothesis,
            )
            for e in events[:5]
        ]

        # --- Feedback metrics ---
        acceptance_rate = self._calculate_acceptance_rate(since)

        # --- Generate narrative with LLM (or fallback) ---
        narrative, key_actions, blockers, next_steps = self._generate_narrative(
            period=period,
            total=total,
            open_count=open_count,
            critical_count=critical_count,
            resolved_count=resolved_count,
            top_risks=top_risks,
            acceptance_rate=acceptance_rate,
        )

        return ExecutiveSummaryResponse(
            period=period,
            generated_at=datetime.utcnow(),
            total_events=total,
            open_events=open_count,
            critical_events=critical_count,
            resolved_events=resolved_count,
            top_risks=top_risks,
            narrative=narrative,
            key_actions=key_actions,
            blockers=blockers,
            next_steps=next_steps,
            acceptance_rate=acceptance_rate,
        )

    def _calculate_acceptance_rate(self, since: datetime) -> Optional[float]:
        """Calculates the AI recommendation acceptance rate for the period."""
        try:
            total_feedback = self.db.query(Feedback).filter(
                Feedback.created_at >= since
            ).count()

            if total_feedback == 0:
                return None

            accepted = self.db.query(Feedback).filter(
                Feedback.created_at >= since,
                Feedback.decision == "accepted"
            ).count()

            return round(accepted / total_feedback, 3)
        except Exception as e:
            logger.warning(f"Could not calculate acceptance rate: {e}")
            return None

    def _generate_narrative(
        self,
        period: str,
        total: int,
        open_count: int,
        critical_count: int,
        resolved_count: int,
        top_risks: List[RiskItem],
        acceptance_rate: Optional[float],
    ):
        """Generates narrative text. Uses LLM if available, otherwise rule-based."""

        # Rule-based fallback narrative
        period_label = {"shift": "this shift", "day": "today", "week": "this week"}.get(period, "this period")

        if total == 0:
            narrative = f"No operational events were detected {period_label}. All monitored chillers are operating within normal parameters."
            return narrative, [], [], ["Continue standard monitoring protocol."]

        # Determine overall status
        if critical_count > 0:
            status_text = f"CRITICAL — {critical_count} critical event(s) require immediate attention."
        elif open_count > 3:
            status_text = f"ELEVATED — {open_count} open events require investigation."
        else:
            status_text = f"NORMAL — {open_count} open event(s) under monitoring."

        narrative = (
            f"Operational status {period_label}: {status_text} "
            f"A total of {total} events were detected, with {resolved_count} resolved "
            f"and {open_count} still open. "
        )

        if top_risks:
            top = top_risks[0]
            narrative += (
                f"The highest-priority risk is on {top.chiller_id} "
                f"({top.fault_type or 'unclassified'}, priority score: {top.priority_score:.2f}). "
            )

        if acceptance_rate is not None:
            narrative += f"AI recommendation acceptance rate: {acceptance_rate:.0%}."

        # Key actions
        key_actions = []
        for risk in top_risks[:3]:
            if risk.severity in ("critical", "high"):
                key_actions.append(
                    f"Address {risk.fault_type or 'anomaly'} on {risk.chiller_id} (priority: {risk.priority_score:.2f})"
                )

        # Blockers
        blockers = []
        if critical_count > 0:
            blockers.append(f"{critical_count} critical event(s) pending resolution")

        # Next steps
        next_steps = ["Review open events in ARIA Ops Copilot dashboard."]
        if open_count > 0:
            next_steps.append("Assign responsible engineers to open events.")
        if resolved_count > 0:
            next_steps.append("Review resolved events for lessons learned.")

        # LLM enhancement if available
        if self.llm and self.llm.llm.available:
            try:
                system_prompt = """You are ARIA's Executive Reporting Agent.
Generate a professional operational summary for management.
Be concise, factual, and action-oriented. No technical jargon.
Respond ONLY with JSON: {
  "narrative": "2-3 sentence operational summary",
  "key_actions": ["action 1", "action 2"],
  "blockers": ["blocker 1"],
  "next_steps": ["step 1", "step 2"]
}"""
                context = f"""Period: {period}
Total events: {total} | Open: {open_count} | Critical: {critical_count} | Resolved: {resolved_count}
Top risks: {[f"{r.chiller_id}: {r.fault_type} (score {r.priority_score:.2f})" for r in top_risks[:3]]}
AI acceptance rate: {f"{acceptance_rate:.0%}" if acceptance_rate else "N/A"}"""

                import json
                raw = self.llm.llm.complete(system_prompt, context, max_tokens=500)
                data = json.loads(raw.strip())
                narrative = data.get("narrative", narrative)
                key_actions = data.get("key_actions", key_actions)
                blockers = data.get("blockers", blockers)
                next_steps = data.get("next_steps", next_steps)
            except Exception as e:
                logger.warning(f"LLM narrative generation failed, using fallback: {e}")

        return narrative, key_actions, blockers, next_steps


# ---------------------------------------------------------------------------
# Feedback Service
# ---------------------------------------------------------------------------
class FeedbackService:
    """
    Records and analyzes human feedback on AI recommendations.
    This is the human-in-the-loop layer that enables continuous improvement.
    """

    def __init__(self, db: Session):
        self.db = db

    def record_feedback(self, feedback_data: FeedbackCreate) -> Feedback:
        """Records human feedback for a recommendation."""
        feedback = Feedback(
            recommendation_id=feedback_data.recommendation_id,
            event_id=feedback_data.event_id,
            decision=feedback_data.decision,
            justification=feedback_data.justification,
            modified_action=feedback_data.modified_action,
            operator_id=feedback_data.operator_id,
            operator_role=feedback_data.operator_role,
            usefulness_rating=feedback_data.usefulness_rating,
        )
        self.db.add(feedback)

        # Update recommendation status
        rec = self.db.query(Recommendation).filter(
            Recommendation.id == feedback_data.recommendation_id
        ).first()
        if rec:
            rec.status = feedback_data.decision  # 'accepted' | 'rejected' | 'modified'

        # Audit log
        audit = DecisionLog(
            event_id=feedback_data.event_id,
            entity_type="feedback",
            entity_id=feedback.id,
            action=f"recommendation_{feedback_data.decision}",
            actor=feedback_data.operator_id or "operator",
            previous_state="pending",
            new_state=feedback_data.decision,
            extra_metadata={
                "recommendation_id": str(feedback_data.recommendation_id),
                "usefulness_rating": feedback_data.usefulness_rating,
            },
        )
        self.db.add(audit)
        self.db.flush()

        logger.info(f"Feedback recorded: {feedback_data.decision} for recommendation {feedback_data.recommendation_id}")
        return feedback

    def get_event_feedback_summary(self, event_id: UUID) -> FeedbackSummary:
        """Returns a feedback summary for a specific event."""
        feedbacks = self.db.query(Feedback).filter(
            Feedback.event_id == event_id
        ).all()

        total = len(feedbacks)
        if total == 0:
            return FeedbackSummary(
                total=0, accepted=0, rejected=0, modified=0,
                acceptance_rate=0.0, avg_usefulness=None
            )

        accepted = sum(1 for f in feedbacks if f.decision == "accepted")
        rejected = sum(1 for f in feedbacks if f.decision == "rejected")
        modified = sum(1 for f in feedbacks if f.decision == "modified")

        ratings = [f.usefulness_rating for f in feedbacks if f.usefulness_rating is not None]
        avg_usefulness = round(sum(ratings) / len(ratings), 2) if ratings else None

        return FeedbackSummary(
            total=total,
            accepted=accepted,
            rejected=rejected,
            modified=modified,
            acceptance_rate=round(accepted / total, 3),
            avg_usefulness=avg_usefulness,
        )

    def get_global_feedback_stats(self, days: int = 30) -> Dict[str, Any]:
        """Returns global feedback statistics for the last N days."""
        since = datetime.utcnow() - timedelta(days=days)

        feedbacks = self.db.query(Feedback).filter(
            Feedback.created_at >= since
        ).all()

        total = len(feedbacks)
        if total == 0:
            return {"total": 0, "acceptance_rate": None, "avg_usefulness": None}

        accepted = sum(1 for f in feedbacks if f.decision == "accepted")
        ratings = [f.usefulness_rating for f in feedbacks if f.usefulness_rating is not None]

        return {
            "total": total,
            "accepted": accepted,
            "rejected": sum(1 for f in feedbacks if f.decision == "rejected"),
            "modified": sum(1 for f in feedbacks if f.decision == "modified"),
            "acceptance_rate": round(accepted / total, 3),
            "avg_usefulness": round(sum(ratings) / len(ratings), 2) if ratings else None,
            "period_days": days,
        }


# ---------------------------------------------------------------------------
# Audit Service
# ---------------------------------------------------------------------------
class AuditService:
    """
    Provides audit trail queries for compliance and post-incident review.
    """

    def __init__(self, db: Session):
        self.db = db

    def get_event_audit_trail(self, event_id: UUID) -> List[DecisionLogResponse]:
        """Returns the full audit trail for a specific event, ordered chronologically."""
        logs = self.db.query(DecisionLog).filter(
            DecisionLog.event_id == event_id
        ).order_by(DecisionLog.created_at.asc()).all()

        return [
            DecisionLogResponse(
                id=log.id,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                action=log.action,
                actor=log.actor,
                previous_state=log.previous_state,
                new_state=log.new_state,
                extra_metadata=log.extra_metadata,
                created_at=log.created_at,
            )
            for log in logs
        ]

    def get_recent_system_activity(self, limit: int = 50) -> List[DecisionLogResponse]:
        """Returns the most recent system-wide decision log entries."""
        logs = self.db.query(DecisionLog).order_by(
            DecisionLog.created_at.desc()
        ).limit(limit).all()

        return [
            DecisionLogResponse(
                id=log.id,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                action=log.action,
                actor=log.actor,
                previous_state=log.previous_state,
                new_state=log.new_state,
                extra_metadata=log.extra_metadata,
                created_at=log.created_at,
            )
            for log in logs
        ]

    def log_event_status_change(
        self,
        event: CopilotEvent,
        new_status: str,
        actor: str = "system",
        notes: Optional[str] = None,
    ):
        """Records an event status change in the audit log."""
        log = DecisionLog(
            event_id=event.id,
            entity_type="event",
            entity_id=event.id,
            action=f"event_status_changed_to_{new_status}",
            actor=actor,
            previous_state=event.status,
            new_state=new_status,
            extra_metadata={"notes": notes} if notes else None,
        )
        self.db.add(log)
        self.db.flush()
