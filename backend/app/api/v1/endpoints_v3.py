"""
ARIA V3 — FastAPI Endpoints (RAG Copilot + Kafka Status)
=========================================================
New endpoints added in V3:

  POST /api/v1/copilot/query   — RAG-powered operational Q&A
  GET  /api/v1/copilot/health  — RAG service health check
  GET  /api/v1/kafka/status    — Kafka consumer group status
  GET  /api/v1/kafka/topics    — Kafka topic metadata
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["V3 — Copilot & Streaming"])


# ── Request / Response Schemas ────────────────────────────────────────────────

class CopilotQueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Natural language question about chiller operations.",
        examples=["What does a drop in suction pressure indicate?"],
    )
    chiller_id: Optional[str] = Field(
        None,
        description="If provided, the latest sensor readings for this chiller are included as context.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of document chunks to retrieve for context.",
    )


class RetrievedChunkSchema(BaseModel):
    source: str
    content: str
    similarity: float
    chunk_index: int


class CopilotQueryResponse(BaseModel):
    question: str
    answer: str
    sources: List[str]
    retrieved_chunks: List[RetrievedChunkSchema]
    model_used: str
    tokens_used: Optional[int]
    context_window_chars: int


class KafkaTopicInfo(BaseModel):
    topic: str
    partitions: int
    messages_in_rate: Optional[float] = None


class KafkaStatusResponse(BaseModel):
    consumer_group: str
    bootstrap_servers: str
    subscribed_topics: List[str]
    status: str


# ── Copilot Endpoints ─────────────────────────────────────────────────────────

@router.post(
    "/copilot/query",
    response_model=CopilotQueryResponse,
    summary="Ask the ARIA Operational Copilot",
    description=(
        "Submit a natural language question about NH₃ chiller operations. "
        "ARIA retrieves relevant technical documentation and generates a "
        "grounded answer using RAG (Retrieval-Augmented Generation)."
    ),
)
async def copilot_query(request: CopilotQueryRequest):
    """
    RAG-powered Q&A endpoint.

    Example questions:
    - "What does a high discharge pressure indicate?"
    - "CHILLER-01 has an anomaly score of 0.82. What should I check first?"
    - "What are the safety protocols for an ammonia leak?"
    """
    from backend.app.services.rag_service import get_rag_service
    from backend.app.services.sensor_service import get_latest_reading

    rag_svc = get_rag_service()

    # Optionally enrich with live sensor data
    sensor_context = None
    if request.chiller_id:
        try:
            latest = await get_latest_reading(request.chiller_id)
            if latest:
                sensor_context = {
                    "chiller_id": latest.get("chiller_id"),
                    "suction_pressure_bar": latest.get("suction_pressure_bar"),
                    "discharge_pressure_bar": latest.get("discharge_pressure_bar"),
                    "suction_temp_c": latest.get("suction_temp_c"),
                    "discharge_temp_c": latest.get("discharge_temp_c"),
                    "compressor_current_a": latest.get("compressor_current_a"),
                    "anomaly_score": latest.get("anomaly_score"),
                    "is_anomaly": latest.get("is_anomaly"),
                    "fault_type": latest.get("fault_type"),
                }
        except Exception as exc:
            logger.warning(f"Could not fetch sensor context for {request.chiller_id}: {exc}")

    try:
        result = rag_svc.query(
            question=request.question,
            sensor_context=sensor_context,
            top_k=request.top_k,
        )
    except EnvironmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"RAG service unavailable: {exc}",
        )
    except Exception as exc:
        logger.exception(f"RAG query failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing your question.",
        )

    return CopilotQueryResponse(
        question=request.question,
        answer=result.answer,
        sources=result.sources,
        retrieved_chunks=[
            RetrievedChunkSchema(
                source=c.source,
                content=c.content[:300] + "..." if len(c.content) > 300 else c.content,
                similarity=round(c.similarity, 4),
                chunk_index=c.chunk_index,
            )
            for c in result.retrieved_chunks
        ],
        model_used=result.model_used,
        tokens_used=result.tokens_used,
        context_window_chars=result.context_window_chars,
    )


@router.get(
    "/copilot/health",
    summary="RAG Copilot Health Check",
)
async def copilot_health():
    """Check if the RAG service and vector store are accessible."""
    import os
    import psycopg2

    checks = {
        "openai_api_key": bool(os.getenv("OPENAI_API_KEY")),
        "anthropic_api_key": bool(os.getenv("ANTHROPIC_API_KEY")),
        "vector_store": False,
        "document_count": 0,
    }

    try:
        conn = psycopg2.connect(os.getenv("DATABASE_URL", ""))
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM document_chunks;")
            checks["document_count"] = cur.fetchone()[0]
            checks["vector_store"] = True
        conn.close()
    except Exception as exc:
        checks["vector_store_error"] = str(exc)

    overall = "healthy" if checks["vector_store"] else "degraded"
    return {"status": overall, "checks": checks}


# ── Kafka Endpoints ───────────────────────────────────────────────────────────

@router.get(
    "/kafka/status",
    response_model=KafkaStatusResponse,
    summary="Kafka Consumer Status",
)
async def kafka_status():
    """Return the status of the ARIA Kafka consumer group."""
    import os
    from confluent_kafka.admin import AdminClient

    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

    try:
        admin = AdminClient({"bootstrap.servers": bootstrap_servers})
        metadata = admin.list_topics(timeout=5)
        topics = [
            t for t in metadata.topics.keys()
            if not t.startswith("_")  # Exclude internal topics
        ]
        return KafkaStatusResponse(
            consumer_group="aria-backend-inference",
            bootstrap_servers=bootstrap_servers,
            subscribed_topics=topics,
            status="connected",
        )
    except Exception as exc:
        return KafkaStatusResponse(
            consumer_group="aria-backend-inference",
            bootstrap_servers=bootstrap_servers,
            subscribed_topics=[],
            status=f"unavailable: {str(exc)[:100]}",
        )


@router.get(
    "/kafka/topics",
    summary="Kafka Topic Metadata",
)
async def kafka_topics():
    """Return metadata for all ARIA Kafka topics."""
    import os
    from confluent_kafka.admin import AdminClient

    bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    aria_topics = ["sensor_readings", "anomaly_events", "retraining_signals"]

    try:
        admin = AdminClient({"bootstrap.servers": bootstrap_servers})
        metadata = admin.list_topics(timeout=5)
        result = []
        for topic_name in aria_topics:
            if topic_name in metadata.topics:
                topic_meta = metadata.topics[topic_name]
                result.append({
                    "topic": topic_name,
                    "partitions": len(topic_meta.partitions),
                    "status": "active",
                })
            else:
                result.append({
                    "topic": topic_name,
                    "partitions": 0,
                    "status": "not_created",
                })
        return {"topics": result, "broker": bootstrap_servers}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Kafka unavailable: {exc}",
        )
