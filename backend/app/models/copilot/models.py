"""
ARIA Ops Copilot — SQLAlchemy Models (V4)
==========================================
Defines the ORM models for the decision-support layer:
  - CopilotEvent
  - Recommendation
  - Playbook / PlaybookStep / PlaybookExecution / PlaybookStepLog
  - Feedback
  - DecisionLog
  - DocumentReference
"""

import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    Column, String, Float, Boolean, Integer, Text, DateTime,
    ForeignKey, ARRAY, JSON, CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


def _uuid():
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# CopilotEvent
# ---------------------------------------------------------------------------
class CopilotEvent(Base):
    __tablename__ = "copilot_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_type = Column(String(50), nullable=False)
    source_id = Column(String(255), nullable=True)
    chiller_id = Column(String(50), nullable=False, index=True)
    fault_type = Column(String(100), nullable=True)
    severity = Column(String(20), nullable=False, default="medium")
    priority_score = Column(Float, nullable=False, default=0.0)
    urgency_score = Column(Float, nullable=False, default=0.0)
    impact_score = Column(Float, nullable=False, default=0.0)
    handling_tier = Column(String(20), nullable=False, default="monitor")
    status = Column(String(30), nullable=False, default="open", index=True)
    top_hypothesis = Column(Text, nullable=True)
    hypothesis_confidence = Column(Float, nullable=True)
    signal_snapshot = Column(JSONB, nullable=True)
    context_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    recommendations = relationship("Recommendation", back_populates="event", cascade="all, delete-orphan")
    playbook_executions = relationship("PlaybookExecution", back_populates="event", cascade="all, delete-orphan")
    feedback = relationship("Feedback", back_populates="event", cascade="all, delete-orphan")
    decision_logs = relationship("DecisionLog", back_populates="event", cascade="all, delete-orphan")
    document_references = relationship(
        "DocumentReference",
        primaryjoin="and_(DocumentReference.entity_type=='event', foreign(DocumentReference.entity_id)==CopilotEvent.id)",
        cascade="all, delete-orphan",
        overlaps="document_references"
    )


# ---------------------------------------------------------------------------
# Recommendation
# ---------------------------------------------------------------------------
class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(UUID(as_uuid=True), ForeignKey("copilot_events.id", ondelete="CASCADE"), nullable=False, index=True)
    rec_type = Column(String(30), nullable=False)
    action_text = Column(Text, nullable=False)
    rationale = Column(Text, nullable=False)
    risk_if_ignored = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=False, default=0.0)
    grounding_sources = Column(JSONB, nullable=True)
    technical_explanation = Column(Text, nullable=True)
    executive_summary = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    generated_by = Column(String(50), default="llm_orchestrator")
    model_version = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    event = relationship("CopilotEvent", back_populates="recommendations")
    feedback = relationship("Feedback", back_populates="recommendation", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# Playbook
# ---------------------------------------------------------------------------
class Playbook(Base):
    __tablename__ = "playbooks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    fault_types = Column(ARRAY(Text), nullable=True)
    severity_levels = Column(ARRAY(Text), nullable=True)
    estimated_duration_min = Column(Integer, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    version = Column(String(20), nullable=False, default="1.0")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    steps = relationship("PlaybookStep", back_populates="playbook", cascade="all, delete-orphan", order_by="PlaybookStep.step_order")
    executions = relationship("PlaybookExecution", back_populates="playbook")


# ---------------------------------------------------------------------------
# PlaybookStep
# ---------------------------------------------------------------------------
class PlaybookStep(Base):
    __tablename__ = "playbook_steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    playbook_id = Column(UUID(as_uuid=True), ForeignKey("playbooks.id", ondelete="CASCADE"), nullable=False)
    step_order = Column(Integer, nullable=False)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=False)
    step_type = Column(String(30), nullable=False, default="action")
    expected_evidence = Column(Text, nullable=True)
    is_critical = Column(Boolean, nullable=False, default=False)

    # Relationships
    playbook = relationship("Playbook", back_populates="steps")


# ---------------------------------------------------------------------------
# PlaybookExecution
# ---------------------------------------------------------------------------
class PlaybookExecution(Base):
    __tablename__ = "playbook_executions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(UUID(as_uuid=True), ForeignKey("copilot_events.id", ondelete="CASCADE"), nullable=False, index=True)
    playbook_id = Column(UUID(as_uuid=True), ForeignKey("playbooks.id"), nullable=False)
    triggered_by = Column(String(100), nullable=True)
    status = Column(String(30), nullable=False, default="in_progress")
    current_step = Column(Integer, nullable=False, default=1)
    completion_notes = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    event = relationship("CopilotEvent", back_populates="playbook_executions")
    playbook = relationship("Playbook", back_populates="executions")
    step_logs = relationship("PlaybookStepLog", back_populates="execution", cascade="all, delete-orphan")


# ---------------------------------------------------------------------------
# PlaybookStepLog
# ---------------------------------------------------------------------------
class PlaybookStepLog(Base):
    __tablename__ = "playbook_step_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), ForeignKey("playbook_executions.id", ondelete="CASCADE"), nullable=False)
    step_id = Column(UUID(as_uuid=True), ForeignKey("playbook_steps.id"), nullable=False)
    step_order = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    evidence_text = Column(Text, nullable=True)
    operator_notes = Column(Text, nullable=True)
    completed_by = Column(String(100), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    execution = relationship("PlaybookExecution", back_populates="step_logs")


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------
class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    recommendation_id = Column(UUID(as_uuid=True), ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id = Column(UUID(as_uuid=True), ForeignKey("copilot_events.id", ondelete="CASCADE"), nullable=False, index=True)
    decision = Column(String(20), nullable=False)
    justification = Column(Text, nullable=True)
    modified_action = Column(Text, nullable=True)
    operator_id = Column(String(100), nullable=True)
    operator_role = Column(String(50), nullable=True)
    usefulness_rating = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    recommendation = relationship("Recommendation", back_populates="feedback")
    event = relationship("CopilotEvent", back_populates="feedback")


# ---------------------------------------------------------------------------
# DecisionLog
# ---------------------------------------------------------------------------
class DecisionLog(Base):
    __tablename__ = "decision_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(UUID(as_uuid=True), ForeignKey("copilot_events.id"), nullable=True, index=True)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=False)
    action = Column(String(100), nullable=False)
    actor = Column(String(100), nullable=True)
    previous_state = Column(String(50), nullable=True)
    new_state = Column(String(50), nullable=True)
    extra_metadata = Column(JSONB, nullable=True)  # renamed: "metadata" conflicts with SQLAlchemy Base.metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Relationships
    event = relationship("CopilotEvent", back_populates="decision_logs")


# ---------------------------------------------------------------------------
# DocumentReference
# ---------------------------------------------------------------------------
class DocumentReference(Base):
    __tablename__ = "document_references"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=False)
    document_name = Column(String(300), nullable=False)
    chunk_text = Column(Text, nullable=False)
    relevance_score = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
