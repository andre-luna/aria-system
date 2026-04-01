"""
ARIA Ops Copilot — Pydantic Schemas (V4)
=========================================
Request/Response models for all Copilot endpoints.
Designed to be strict, self-documenting, and safe for LLM output parsing.
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from enum import Enum

from pydantic import BaseModel, Field, validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class SeverityLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class HandlingTier(str, Enum):
    monitor = "monitor"
    investigate = "investigate"
    act_now = "act_now"
    escalate = "escalate"


class EventStatus(str, Enum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    dismissed = "dismissed"


class RecType(str, Enum):
    immediate = "immediate"
    investigate = "investigate"
    mitigate = "mitigate"
    escalate = "escalate"


class RecStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    superseded = "superseded"


class FeedbackDecision(str, Enum):
    accepted = "accepted"
    rejected = "rejected"
    modified = "modified"


class PlaybookExecutionStatus(str, Enum):
    in_progress = "in_progress"
    completed = "completed"
    aborted = "aborted"


class StepStatus(str, Enum):
    pending = "pending"
    done = "done"
    skipped = "skipped"
    failed = "failed"


# ---------------------------------------------------------------------------
# CopilotEvent Schemas
# ---------------------------------------------------------------------------
class CopilotEventBase(BaseModel):
    chiller_id: str
    source_type: str
    source_id: Optional[str] = None
    fault_type: Optional[str] = None
    severity: SeverityLevel = SeverityLevel.medium
    signal_snapshot: Optional[Dict[str, Any]] = None


class CopilotEventCreate(CopilotEventBase):
    pass


class CopilotEventResponse(CopilotEventBase):
    id: UUID
    priority_score: float = Field(..., ge=0.0, le=1.0)
    urgency_score: float = Field(..., ge=0.0, le=1.0)
    impact_score: float = Field(..., ge=0.0, le=1.0)
    handling_tier: HandlingTier
    status: EventStatus
    top_hypothesis: Optional[str] = None
    hypothesis_confidence: Optional[float] = None
    context_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EventQueueItem(BaseModel):
    """Lightweight event for the priority queue view."""
    id: UUID
    chiller_id: str
    fault_type: Optional[str]
    severity: SeverityLevel
    priority_score: float
    urgency_score: float
    handling_tier: HandlingTier
    status: EventStatus
    top_hypothesis: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class EventQueueResponse(BaseModel):
    events: List[EventQueueItem]
    total: int
    open_count: int
    critical_count: int
    act_now_count: int


# ---------------------------------------------------------------------------
# Recommendation Schemas
# ---------------------------------------------------------------------------
class GroundingSource(BaseModel):
    document_name: str
    chunk_text: str
    relevance_score: float


class RecommendationResponse(BaseModel):
    id: UUID
    event_id: UUID
    rec_type: RecType
    action_text: str
    rationale: str
    risk_if_ignored: Optional[str]
    confidence_score: float
    grounding_sources: Optional[List[GroundingSource]]
    technical_explanation: Optional[str]
    executive_summary: Optional[str]
    status: RecStatus
    generated_by: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Event Detail (full enriched view)
# ---------------------------------------------------------------------------
class EventDetailResponse(BaseModel):
    event: CopilotEventResponse
    recommendations: List[RecommendationResponse]
    suggested_playbook: Optional[PlaybookSummary] = None
    active_execution: Optional[PlaybookExecutionResponse] = None
    feedback_summary: Optional[FeedbackSummary] = None
    document_references: List[DocumentReferenceResponse] = []


# ---------------------------------------------------------------------------
# Playbook Schemas
# ---------------------------------------------------------------------------
class PlaybookStepResponse(BaseModel):
    id: UUID
    step_order: int
    title: str
    description: str
    step_type: str
    expected_evidence: Optional[str]
    is_critical: bool

    class Config:
        from_attributes = True


class PlaybookSummary(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    estimated_duration_min: Optional[int]
    step_count: int

    class Config:
        from_attributes = True


class PlaybookDetailResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    fault_types: Optional[List[str]]
    severity_levels: Optional[List[str]]
    estimated_duration_min: Optional[int]
    version: str
    steps: List[PlaybookStepResponse]

    class Config:
        from_attributes = True


class PlaybookExecutionCreate(BaseModel):
    event_id: UUID
    playbook_id: UUID
    triggered_by: Optional[str] = "operator"


class StepLogUpdate(BaseModel):
    status: StepStatus
    evidence_text: Optional[str] = None
    operator_notes: Optional[str] = None
    completed_by: Optional[str] = None


class PlaybookStepLogResponse(BaseModel):
    id: UUID
    step_id: UUID
    step_order: int
    status: StepStatus
    evidence_text: Optional[str]
    operator_notes: Optional[str]
    completed_by: Optional[str]
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class PlaybookExecutionResponse(BaseModel):
    id: UUID
    event_id: UUID
    playbook_id: UUID
    triggered_by: Optional[str]
    status: PlaybookExecutionStatus
    current_step: int
    completion_notes: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    step_logs: List[PlaybookStepLogResponse] = []

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Feedback Schemas
# ---------------------------------------------------------------------------
class FeedbackCreate(BaseModel):
    recommendation_id: UUID
    event_id: UUID
    decision: FeedbackDecision
    justification: Optional[str] = None
    modified_action: Optional[str] = None
    operator_id: Optional[str] = None
    operator_role: Optional[str] = None
    usefulness_rating: Optional[int] = Field(None, ge=1, le=5)


class FeedbackResponse(BaseModel):
    id: UUID
    recommendation_id: UUID
    event_id: UUID
    decision: FeedbackDecision
    justification: Optional[str]
    modified_action: Optional[str]
    operator_id: Optional[str]
    operator_role: Optional[str]
    usefulness_rating: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class FeedbackSummary(BaseModel):
    total: int
    accepted: int
    rejected: int
    modified: int
    acceptance_rate: float
    avg_usefulness: Optional[float]


# ---------------------------------------------------------------------------
# Decision Log Schemas
# ---------------------------------------------------------------------------
class DecisionLogResponse(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    action: str
    actor: Optional[str]
    previous_state: Optional[str]
    new_state: Optional[str]
    extra_metadata: Optional[Dict[str, Any]] = None  # renamed from 'metadata' to avoid SQLAlchemy conflict
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Document Reference Schemas
# ---------------------------------------------------------------------------
class DocumentReferenceResponse(BaseModel):
    id: UUID
    document_name: str
    chunk_text: str
    relevance_score: Optional[float]

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Executive Summary Schemas
# ---------------------------------------------------------------------------
class ExecutiveSummaryRequest(BaseModel):
    period: str = Field("shift", description="'shift' | 'day' | 'week'")
    include_resolved: bool = False


class RiskItem(BaseModel):
    chiller_id: str
    fault_type: Optional[str]
    severity: str
    priority_score: float
    top_hypothesis: Optional[str]


class ExecutiveSummaryResponse(BaseModel):
    period: str
    generated_at: datetime
    total_events: int
    open_events: int
    critical_events: int
    resolved_events: int
    top_risks: List[RiskItem]
    narrative: str
    key_actions: List[str]
    blockers: List[str]
    next_steps: List[str]
    acceptance_rate: Optional[float]


# ---------------------------------------------------------------------------
# Copilot Analyze Request (trigger full analysis for an event)
# ---------------------------------------------------------------------------
class AnalyzeEventRequest(BaseModel):
    event_id: UUID
    persona: str = Field("operator", description="'operator' | 'engineer' | 'manager'")


class AnalyzeEventResponse(BaseModel):
    event_id: UUID
    priority_score: float
    urgency_score: float
    impact_score: float
    handling_tier: HandlingTier
    top_hypothesis: str
    hypothesis_confidence: float
    recommendations: List[RecommendationResponse]
    suggested_playbook: Optional[PlaybookSummary]
    context_summary: str


# Forward reference resolution
EventDetailResponse.model_rebuild()
