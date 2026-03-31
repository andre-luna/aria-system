"""
ARIA V3 — RAG (Retrieval-Augmented Generation) Service
=======================================================
Provides an operational Q&A copilot for NH₃ chiller operators.
When an anomaly is detected, operators can ask natural language questions
and receive grounded answers backed by technical documentation.

Architecture:
  1. Retrieve: Semantic search over document_chunks (pgvector cosine similarity)
  2. Augment:  Build a context-rich prompt with retrieved chunks + live sensor data
  3. Generate: Call OpenAI GPT-4o (or Anthropic Claude) for the final answer

The service is intentionally LLM-provider agnostic — it can switch between
OpenAI and Anthropic via the LLM_PROVIDER environment variable.
"""

import logging
import os
from dataclasses import dataclass, field
from typing import List, Optional

import psycopg2
from openai import OpenAI

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://aria:aria_password@localhost:5432/aria_db"
)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")  # "openai" | "anthropic"
EMBEDDING_MODEL = "text-embedding-3-small"
CHAT_MODEL_OPENAI = "gpt-4o"
CHAT_MODEL_ANTHROPIC = "claude-3-5-sonnet-20241022"
TOP_K_CHUNKS = 5
MAX_CONTEXT_CHARS = 6000


# ── Data Classes ──────────────────────────────────────────────────────────────

@dataclass
class RetrievedChunk:
    source: str
    content: str
    similarity: float
    chunk_index: int


@dataclass
class RAGResponse:
    answer: str
    sources: List[str]
    retrieved_chunks: List[RetrievedChunk]
    model_used: str
    tokens_used: Optional[int] = None
    context_window_chars: int = 0


# ── Retrieval ─────────────────────────────────────────────────────────────────

class VectorRetriever:
    """Retrieves semantically similar document chunks from pgvector."""

    def __init__(self):
        self._client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

    def embed_query(self, query: str) -> List[float]:
        if not self._client:
            raise EnvironmentError("OPENAI_API_KEY is required for embedding generation.")
        response = self._client.embeddings.create(
            model=EMBEDDING_MODEL, input=query
        )
        return response.data[0].embedding

    def retrieve(self, query: str, top_k: int = TOP_K_CHUNKS) -> List[RetrievedChunk]:
        """Return the top-k most relevant chunks for a given query."""
        embedding = self.embed_query(query)
        embedding_str = "[" + ",".join(map(str, embedding)) + "]"

        conn = psycopg2.connect(DATABASE_URL)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT source, content, chunk_index,
                           1 - (embedding <=> %s::vector) AS similarity
                    FROM document_chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (embedding_str, embedding_str, top_k),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        return [
            RetrievedChunk(
                source=row[0],
                content=row[1],
                chunk_index=row[2],
                similarity=float(row[3]),
            )
            for row in rows
        ]


# ── Prompt Builder ────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are ARIA Copilot, an expert AI assistant specialised in
industrial NH₃ (ammonia) refrigeration systems. You help plant operators and
maintenance engineers diagnose faults, interpret sensor data, and take safe
corrective actions.

Guidelines:
- Always ground your answers in the provided technical documentation context.
- When sensor data is provided, reference specific values in your analysis.
- Prioritise safety — always mention relevant safety protocols for ammonia handling.
- Be concise but complete. Use numbered steps for procedures.
- If the context does not contain enough information to answer confidently, say so
  and recommend consulting the original equipment manufacturer (OEM) manual.
- Cite the source document when referencing specific procedures or thresholds.
"""


def build_prompt(
    question: str,
    chunks: List[RetrievedChunk],
    sensor_context: Optional[dict] = None,
) -> str:
    """Assemble the augmented prompt from retrieved chunks and live sensor data."""
    context_parts = []

    # Add retrieved documentation chunks
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(
            f"[Document {i} — Source: {chunk.source} | Similarity: {chunk.similarity:.3f}]\n"
            f"{chunk.content}"
        )

    context_text = "\n\n---\n\n".join(context_parts)

    # Truncate if too long
    if len(context_text) > MAX_CONTEXT_CHARS:
        context_text = context_text[:MAX_CONTEXT_CHARS] + "\n... [truncated]"

    # Add live sensor snapshot if provided
    sensor_section = ""
    if sensor_context:
        sensor_lines = "\n".join(
            f"  - {k}: {v}" for k, v in sensor_context.items() if v is not None
        )
        sensor_section = f"\n\n## Current Sensor Readings (Live)\n{sensor_lines}"

    return (
        f"## Technical Documentation Context\n\n{context_text}"
        f"{sensor_section}"
        f"\n\n## Operator Question\n{question}"
    )


# ── LLM Generation ────────────────────────────────────────────────────────────

def generate_openai(prompt: str) -> tuple[str, int]:
    client = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model=CHAT_MODEL_OPENAI,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=1024,
    )
    answer = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0
    return answer, tokens


def generate_anthropic(prompt: str) -> tuple[str, int]:
    import anthropic
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=CHAT_MODEL_ANTHROPIC,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    answer = response.content[0].text if response.content else ""
    tokens = (response.usage.input_tokens + response.usage.output_tokens) if response.usage else 0
    return answer, tokens


# ── RAG Service ───────────────────────────────────────────────────────────────

class RAGService:
    """
    Orchestrates retrieval + augmentation + generation for operational Q&A.
    """

    def __init__(self):
        self._retriever = VectorRetriever()
        self._provider = LLM_PROVIDER
        logger.info(f"RAGService initialised — provider={self._provider}")

    def query(
        self,
        question: str,
        sensor_context: Optional[dict] = None,
        top_k: int = TOP_K_CHUNKS,
    ) -> RAGResponse:
        """
        Answer an operational question using RAG.

        Args:
            question:       Natural language question from the operator.
            sensor_context: Optional dict of live sensor readings to include.
            top_k:          Number of document chunks to retrieve.

        Returns:
            RAGResponse with answer, sources and metadata.
        """
        # 1. Retrieve relevant chunks
        chunks = self._retriever.retrieve(question, top_k=top_k)
        logger.info(
            f"Retrieved {len(chunks)} chunks for query: '{question[:60]}...'"
        )

        # 2. Build augmented prompt
        prompt = build_prompt(question, chunks, sensor_context)

        # 3. Generate answer
        if self._provider == "anthropic" and ANTHROPIC_API_KEY:
            answer, tokens = generate_anthropic(prompt)
            model_used = CHAT_MODEL_ANTHROPIC
        else:
            answer, tokens = generate_openai(prompt)
            model_used = CHAT_MODEL_OPENAI

        # 4. Deduplicate sources
        sources = list(dict.fromkeys(c.source for c in chunks))

        return RAGResponse(
            answer=answer,
            sources=sources,
            retrieved_chunks=chunks,
            model_used=model_used,
            tokens_used=tokens,
            context_window_chars=len(prompt),
        )


# ── Singleton ─────────────────────────────────────────────────────────────────

_rag_service: Optional[RAGService] = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
