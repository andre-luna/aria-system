"""
ARIA Ops Copilot — FastAPI Endpoints V4
========================================
REST API for the decision-support layer.

Endpoints:
  POST   /copilot/events/analyze          → Trigger full analysis for a new event
  GET    /copilot/events                  → Priority queue of open events
  GET    /copilot/events/{event_id}       → Full event detail with recommendations
  PATCH  /copilot/events/{event_id}/status → Update event status
  GET    /copilot/events/{event_id}/audit  → Event audit trail

  GET    /copilot/recommendations/{event_id}     → List recommendations for event
  POST   /copilot/recommendations/{rec_id}/feedback → Submit human feedback

  GET    /copilot/playbooks                      → List available playbooks
  GET    /copilot/playbooks/{playbook_id}        → Playbook detail with steps
  POST   /copilot/playbooks/execute              → Start a playbook execution
  PATCH  /copilot/playbooks/executions/{exec_id}/steps/{step_order} → Advance step
  POST   /copilot/playbooks/executions/{exec_id}/abort → Abort execution

  GET    /copilot/summary                        → Executive summary
  GET    /copilot/audit                          → System-wide audit log
  GET    /copilot/feedback/stats                 → Global feedback statistics
"""

import logging
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.copilot.models import (
    CopilotEvent, Recommendation, Playbook, PlaybookExecution,
    PlaybookStep, DecisionLog
)
from app.schemas.copilot.schemas import (
    CopilotEventResponse, EventQueueResponse, EventQueueItem,
    EventDetailResponse, RecommendationResponse, GroundingSource,
    PlaybookDetailResponse, PlaybookSummary, PlaybookStepResponse,
    PlaybookExecutionCreate, PlaybookExecutionResponse, PlaybookStepLogResponse,
    StepLogUpdate, FeedbackCreate, FeedbackResponse, FeedbackSummary,
    ExecutiveSummaryRequest, ExecutiveSummaryResponse,
    DecisionLogResponse, AnalyzeEventRequest, AnalyzeEventResponse,
    SeverityLevel, HandlingTier, EventStatus, RecStatus,
)
from app.services.copilot.context_aggregator import ContextAggregatorService
from app.services.copilot.decision_engine import RiskPrioritizationService, CausalInsightService
from app.services.copilot.recommendation_service import RecommendationService, PlaybookEngine
from app.services.copilot.llm_orchestrator import LLMOrchestrator
from app.services.copilot.executive_service import ExecutiveSummaryService, FeedbackService, AuditService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/copilot", tags=["Ops Copilot V4"])

# Singleton LLM Orchestrator (initialized once at startup)
_llm_orchestrator = None

def get_llm_orchestrator() -> LLMOrchestrator:
    global _llm_orchestrator
    if _llm_orchestrator is None:
        _llm_orchestrator = LLMOrchestrator()
    return _llm_orchestrator


# ---------------------------------------------------------------------------
# Event Analysis — Core Copilot Entry Point
# ---------------------------------------------------------------------------
@router.post("/events/analyze", response_model=AnalyzeEventResponse, status_code=201)
async def analyze_event(
    request: AnalyzeEventRequest,
    db: Session = Depends(get_db),
):
    """
    Triggers the full Copilot analysis pipeline for an existing event.
    Runs: Context Aggregation → Risk Scoring → Causal Insight → LLM Orchestration → Recommendations.
    """
    event = db.query(CopilotEvent).filter(CopilotEvent.id == request.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {request.event_id} not found")

    try:
        # 1. Aggregate context
        aggregator = ContextAggregatorService(db=db)
        context = aggregator.aggregate(
            chiller_id=event.chiller_id,
            fault_type=event.fault_type,
            signal_snapshot=event.signal_snapshot,
        )

        # 2. Risk prioritization
        prioritizer = RiskPrioritizationService()
        priority = prioritizer.calculate(context, fault_type=event.fault_type)

        # 3. Causal insight
        causal_svc = CausalInsightService()
        causal = causal_svc.analyze(context)

        # 4. Update event with scores
        event.priority_score = priority.priority_score
        event.urgency_score = priority.urgency_score
        event.impact_score = priority.impact_score
        event.handling_tier = priority.handling_tier
        event.severity = priority.severity
        event.top_hypothesis = causal.top_hypothesis.fault_type
        event.hypothesis_confidence = causal.top_hypothesis.confidence
        event.context_summary = context.to_context_summary()

        # 5. LLM Orchestration
        orchestrator = get_llm_orchestrator()
        llm_result = orchestrator.run(
            context_summary=event.context_summary,
            fault_type_hint=event.fault_type,
            priority_score=priority.priority_score,
            persona=request.persona,
        )

        # 6. Generate recommendations
        rec_svc = RecommendationService(db=db)
        recommendations = rec_svc.generate_recommendations(
            event=event,
            context=context,
            causal_insight=causal,
            priority=priority,
            rag_documents=context.rag_documents,
        )

        # 7. Enrich recommendations with LLM if available
        if not llm_result.fallback_used and llm_result.triage:
            orchestrator.enrich_recommendations(
                recommendations=recommendations,
                context_summary=event.context_summary,
                triage=llm_result.triage,
                technical=llm_result.technical,
            )

        # 8. Suggest playbook
        pb_engine = PlaybookEngine(db=db)
        suggested_playbook = pb_engine.select_playbook(
            fault_type=causal.top_hypothesis.fault_type,
            severity=priority.severity,
        )

        # 9. Audit log
        audit_log = DecisionLog(
            event_id=event.id,
            entity_type="event",
            entity_id=event.id,
            action="event_analyzed",
            actor="copilot_v4",
            previous_state="open",
            new_state="open",
            extra_metadata={
                "priority_score": priority.priority_score,
                "handling_tier": priority.handling_tier,
                "top_hypothesis": causal.top_hypothesis.fault_type,
                "llm_provider": llm_result.llm_provider,
                "recommendations_count": len(recommendations),
            },
        )
        db.add(audit_log)
        db.commit()
        db.refresh(event)

        # Build response
        pb_summary = None
        if suggested_playbook:
            pb_summary = PlaybookSummary(
                id=suggested_playbook.id,
                name=suggested_playbook.name,
                description=suggested_playbook.description,
                estimated_duration_min=suggested_playbook.estimated_duration_min,
                step_count=len(suggested_playbook.steps),
            )

        return AnalyzeEventResponse(
            event_id=event.id,
            priority_score=event.priority_score,
            urgency_score=event.urgency_score,
            impact_score=event.impact_score,
            handling_tier=HandlingTier(event.handling_tier),
            top_hypothesis=event.top_hypothesis or "unknown",
            hypothesis_confidence=event.hypothesis_confidence or 0.0,
            recommendations=[_map_recommendation(r) for r in recommendations],
            suggested_playbook=pb_summary,
            context_summary=event.context_summary or "",
        )

    except Exception as e:
        db.rollback()
        logger.error(f"Error analyzing event {request.event_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


# ---------------------------------------------------------------------------
# Event Queue
# ---------------------------------------------------------------------------
@router.get("/events", response_model=EventQueueResponse)
async def get_event_queue(
    status: Optional[str] = Query(None, description="Filter by status"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    chiller_id: Optional[str] = Query(None, description="Filter by chiller"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: Session = Depends(get_db),
):
    """Returns the prioritized event queue, sorted by priority score descending."""
    query = db.query(CopilotEvent)

    if status:
        query = query.filter(CopilotEvent.status == status)
    else:
        query = query.filter(CopilotEvent.status.in_(["open", "in_progress"]))

    if severity:
        query = query.filter(CopilotEvent.severity == severity)
    if chiller_id:
        query = query.filter(CopilotEvent.chiller_id == chiller_id)

    total = query.count()
    events = query.order_by(CopilotEvent.priority_score.desc()).offset(offset).limit(limit).all()

    open_count = db.query(CopilotEvent).filter(CopilotEvent.status == "open").count()
    critical_count = db.query(CopilotEvent).filter(CopilotEvent.severity == "critical").count()
    act_now_count = db.query(CopilotEvent).filter(CopilotEvent.handling_tier == "act_now").count()

    return EventQueueResponse(
        events=[EventQueueItem.model_validate(e) for e in events],
        total=total,
        open_count=open_count,
        critical_count=critical_count,
        act_now_count=act_now_count,
    )


@router.get("/events/{event_id}", response_model=EventDetailResponse)
async def get_event_detail(event_id: UUID, db: Session = Depends(get_db)):
    """Returns full event detail including recommendations, playbook, and feedback summary."""
    event = db.query(CopilotEvent).filter(CopilotEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    recommendations = db.query(Recommendation).filter(
        Recommendation.event_id == event_id
    ).order_by(Recommendation.confidence_score.desc()).all()

    # Active playbook execution
    active_execution = db.query(PlaybookExecution).filter(
        PlaybookExecution.event_id == event_id,
        PlaybookExecution.status == "in_progress",
    ).first()

    # Suggested playbook
    pb_engine = PlaybookEngine(db=db)
    suggested_pb = None
    if event.top_hypothesis:
        pb = pb_engine.select_playbook(event.top_hypothesis, event.severity)
        if pb:
            suggested_pb = PlaybookSummary(
                id=pb.id, name=pb.name, description=pb.description,
                estimated_duration_min=pb.estimated_duration_min,
                step_count=len(pb.steps),
            )

    # Feedback summary
    feedback_svc = FeedbackService(db=db)
    fb_summary = feedback_svc.get_event_feedback_summary(event_id)

    return EventDetailResponse(
        event=CopilotEventResponse.model_validate(event),
        recommendations=[_map_recommendation(r) for r in recommendations],
        suggested_playbook=suggested_pb,
        active_execution=_map_execution(active_execution) if active_execution else None,
        feedback_summary=fb_summary,
        document_references=[],
    )


@router.patch("/events/{event_id}/status")
async def update_event_status(
    event_id: UUID,
    new_status: str = Body(..., embed=True),
    actor: str = Body("operator", embed=True),
    notes: Optional[str] = Body(None, embed=True),
    db: Session = Depends(get_db),
):
    """Updates the status of a copilot event."""
    event = db.query(CopilotEvent).filter(CopilotEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    valid_statuses = ["open", "in_progress", "resolved", "dismissed"]
    if new_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

    audit_svc = AuditService(db=db)
    audit_svc.log_event_status_change(event, new_status, actor, notes)

    event.status = new_status
    if new_status == "resolved":
        event.resolved_at = datetime.utcnow()

    db.commit()
    return {"message": f"Event status updated to '{new_status}'", "event_id": str(event_id)}


@router.get("/events/{event_id}/audit", response_model=List[DecisionLogResponse])
async def get_event_audit_trail(event_id: UUID, db: Session = Depends(get_db)):
    """Returns the full audit trail for an event."""
    audit_svc = AuditService(db=db)
    return audit_svc.get_event_audit_trail(event_id)


# ---------------------------------------------------------------------------
# Recommendations & Feedback
# ---------------------------------------------------------------------------
@router.get("/recommendations/{event_id}", response_model=List[RecommendationResponse])
async def get_recommendations(event_id: UUID, db: Session = Depends(get_db)):
    """Returns all recommendations for an event, sorted by confidence."""
    recs = db.query(Recommendation).filter(
        Recommendation.event_id == event_id
    ).order_by(Recommendation.confidence_score.desc()).all()
    return [_map_recommendation(r) for r in recs]


@router.post("/recommendations/{recommendation_id}/feedback", response_model=FeedbackResponse, status_code=201)
async def submit_feedback(
    recommendation_id: UUID,
    feedback_data: FeedbackCreate,
    db: Session = Depends(get_db),
):
    """Submits human feedback for a recommendation (accept/reject/modify)."""
    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")

    feedback_data.recommendation_id = recommendation_id
    fb_svc = FeedbackService(db=db)
    feedback = fb_svc.record_feedback(feedback_data)
    db.commit()
    db.refresh(feedback)

    return FeedbackResponse.model_validate(feedback)


# ---------------------------------------------------------------------------
# Playbooks
# ---------------------------------------------------------------------------
@router.get("/playbooks", response_model=List[PlaybookSummary])
async def list_playbooks(db: Session = Depends(get_db)):
    """Lists all active playbooks."""
    playbooks = db.query(Playbook).filter(Playbook.is_active == True).all()
    return [
        PlaybookSummary(
            id=pb.id, name=pb.name, description=pb.description,
            estimated_duration_min=pb.estimated_duration_min,
            step_count=len(pb.steps),
        )
        for pb in playbooks
    ]


@router.get("/playbooks/{playbook_id}", response_model=PlaybookDetailResponse)
async def get_playbook_detail(playbook_id: UUID, db: Session = Depends(get_db)):
    """Returns a playbook with all its steps."""
    pb = db.query(Playbook).filter(Playbook.id == playbook_id).first()
    if not pb:
        raise HTTPException(status_code=404, detail="Playbook not found")
    return PlaybookDetailResponse.model_validate(pb)


@router.post("/playbooks/execute", response_model=PlaybookExecutionResponse, status_code=201)
async def start_playbook_execution(
    request: PlaybookExecutionCreate,
    db: Session = Depends(get_db),
):
    """Starts a playbook execution for a given event."""
    event = db.query(CopilotEvent).filter(CopilotEvent.id == request.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    playbook = db.query(Playbook).filter(Playbook.id == request.playbook_id).first()
    if not playbook:
        raise HTTPException(status_code=404, detail="Playbook not found")

    pb_engine = PlaybookEngine(db=db)
    execution = pb_engine.start_execution(
        event=event,
        playbook=playbook,
        triggered_by=request.triggered_by or "operator",
    )
    db.commit()
    db.refresh(execution)
    return _map_execution(execution)


@router.patch("/playbooks/executions/{execution_id}/steps/{step_order}", response_model=PlaybookExecutionResponse)
async def advance_playbook_step(
    execution_id: UUID,
    step_order: int,
    update: StepLogUpdate,
    db: Session = Depends(get_db),
):
    """Updates a playbook step and advances to the next one."""
    pb_engine = PlaybookEngine(db=db)
    try:
        execution, _ = pb_engine.advance_step(
            execution_id=str(execution_id),
            step_order=step_order,
            status=update.status,
            evidence_text=update.evidence_text,
            operator_notes=update.operator_notes,
            completed_by=update.completed_by,
        )
        db.commit()
        db.refresh(execution)
        return _map_execution(execution)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/playbooks/executions/{execution_id}/abort")
async def abort_playbook_execution(
    execution_id: UUID,
    reason: str = Body(..., embed=True),
    actor: str = Body("operator", embed=True),
    db: Session = Depends(get_db),
):
    """Aborts a running playbook execution."""
    pb_engine = PlaybookEngine(db=db)
    try:
        execution = pb_engine.abort_execution(str(execution_id), reason, actor)
        db.commit()
        return {"message": "Execution aborted", "execution_id": str(execution_id)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ---------------------------------------------------------------------------
# Executive Summary & Audit
# ---------------------------------------------------------------------------
@router.get("/summary", response_model=ExecutiveSummaryResponse)
async def get_executive_summary(
    period: str = Query("shift", description="'shift' | 'day' | 'week'"),
    include_resolved: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Generates an executive operational summary for the specified period."""
    orchestrator = get_llm_orchestrator()
    summary_svc = ExecutiveSummaryService(db=db, llm_orchestrator=orchestrator)
    return summary_svc.generate(period=period, include_resolved=include_resolved)


@router.get("/audit", response_model=List[DecisionLogResponse])
async def get_system_audit_log(
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
):
    """Returns the most recent system-wide audit log entries."""
    audit_svc = AuditService(db=db)
    return audit_svc.get_recent_system_activity(limit=limit)


@router.get("/feedback/stats")
async def get_feedback_stats(
    days: int = Query(30, le=365),
    db: Session = Depends(get_db),
):
    """Returns global AI recommendation feedback statistics."""
    fb_svc = FeedbackService(db=db)
    return fb_svc.get_global_feedback_stats(days=days)


# ---------------------------------------------------------------------------
# Helper Mappers
# ---------------------------------------------------------------------------
def _map_recommendation(r: Recommendation) -> RecommendationResponse:
    sources = None
    if r.grounding_sources:
        sources = [
            GroundingSource(
                document_name=s.get("document_name", ""),
                chunk_text=s.get("chunk_text", ""),
                relevance_score=s.get("relevance_score", 0.0),
            )
            for s in r.grounding_sources
        ]
    return RecommendationResponse(
        id=r.id,
        event_id=r.event_id,
        rec_type=r.rec_type,
        action_text=r.action_text,
        rationale=r.rationale,
        risk_if_ignored=r.risk_if_ignored,
        confidence_score=r.confidence_score,
        grounding_sources=sources,
        technical_explanation=r.technical_explanation,
        executive_summary=r.executive_summary,
        status=RecStatus(r.status),
        generated_by=r.generated_by or "system",
        created_at=r.created_at,
    )


def _map_execution(e: PlaybookExecution) -> PlaybookExecutionResponse:
    step_logs = [
        PlaybookStepLogResponse(
            id=sl.id,
            step_id=sl.step_id,
            step_order=sl.step_order,
            status=sl.status,
            evidence_text=sl.evidence_text,
            operator_notes=sl.operator_notes,
            completed_by=sl.completed_by,
            completed_at=sl.completed_at,
        )
        for sl in (e.step_logs or [])
    ]
    return PlaybookExecutionResponse(
        id=e.id,
        event_id=e.event_id,
        playbook_id=e.playbook_id,
        triggered_by=e.triggered_by,
        status=e.status,
        current_step=e.current_step,
        completion_notes=e.completion_notes,
        started_at=e.started_at,
        completed_at=e.completed_at,
        step_logs=step_logs,
    )
