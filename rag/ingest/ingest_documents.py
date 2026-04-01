"""
ARIA V3 — RAG Document Ingestion Pipeline
==========================================
Ingests technical documents (NH₃ chiller manuals, IIAR standards, maintenance
procedures) into a pgvector-backed vector store for Retrieval-Augmented Generation.

Pipeline:
  1. Load documents from `rag/knowledge_base/` (PDF, Markdown, TXT)
  2. Split into overlapping chunks (RecursiveCharacterTextSplitter)
  3. Generate embeddings via OpenAI text-embedding-3-small
  4. Upsert into the `document_chunks` table (pgvector extension)

Usage:
  python rag/ingest/ingest_documents.py --docs-dir rag/knowledge_base/
"""

import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Generator, List

import psycopg2
from psycopg2.extras import execute_values
from openai import OpenAI

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://aria:aria_password@localhost:5432/aria_db"
)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536

CHUNK_SIZE = 800          # characters per chunk
CHUNK_OVERLAP = 150       # overlap between consecutive chunks
BATCH_SIZE = 100          # embeddings per API call


# ── Text Splitting ─────────────────────────────────────────────────────────────

def recursive_split(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    Recursively split text on paragraph → sentence → word boundaries.
    Mirrors LangChain's RecursiveCharacterTextSplitter logic without the dependency.
    """
    separators = ["\n\n", "\n", ". ", " ", ""]
    chunks = []

    def _split(t: str, seps: List[str]) -> None:
        if len(t) <= chunk_size:
            if t.strip():
                chunks.append(t.strip())
            return
        sep = seps[0] if seps else ""
        parts = t.split(sep) if sep else list(t)
        current = ""
        for part in parts:
            candidate = current + (sep if current else "") + part
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current.strip():
                    chunks.append(current.strip())
                # Start new chunk with overlap
                overlap_text = current[-overlap:] if len(current) > overlap else current
                current = overlap_text + (sep if overlap_text else "") + part
        if current.strip():
            chunks.append(current.strip())

    _split(text, separators)
    return chunks


# ── Document Loading ──────────────────────────────────────────────────────────

def load_documents(docs_dir: Path) -> Generator[dict, None, None]:
    """Yield dicts with {source, content} for each supported file."""
    supported = {".txt", ".md", ".pdf"}
    for path in sorted(docs_dir.rglob("*")):
        if path.suffix.lower() not in supported:
            continue
        try:
            if path.suffix.lower() == ".pdf":
                content = _extract_pdf(path)
            else:
                content = path.read_text(encoding="utf-8", errors="replace")
            if content.strip():
                yield {"source": str(path.relative_to(docs_dir)), "content": content}
                logger.info(f"Loaded: {path.name} ({len(content):,} chars)")
        except Exception as exc:
            logger.warning(f"Could not load {path}: {exc}")


def _extract_pdf(path: Path) -> str:
    """Extract text from PDF using pdfminer (fallback: empty string)."""
    try:
        from pdfminer.high_level import extract_text
        return extract_text(str(path))
    except ImportError:
        logger.warning("pdfminer not installed; skipping PDF extraction.")
        return ""


# ── Embedding Generation ──────────────────────────────────────────────────────

def generate_embeddings(texts: List[str], client: OpenAI) -> List[List[float]]:
    """Call OpenAI Embeddings API in batches."""
    all_embeddings = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i: i + BATCH_SIZE]
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        all_embeddings.extend([item.embedding for item in response.data])
        logger.debug(f"Embedded batch {i // BATCH_SIZE + 1} ({len(batch)} chunks)")
    return all_embeddings


# ── pgvector Upsert ───────────────────────────────────────────────────────────

def ensure_schema(conn) -> None:
    """Create the pgvector extension and document_chunks table if needed."""
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS document_chunks (
                id          SERIAL PRIMARY KEY,
                source      TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content     TEXT NOT NULL,
                content_hash CHAR(64) NOT NULL,
                metadata    JSONB DEFAULT '{{}}',
                embedding   vector({EMBEDDING_DIMENSIONS}),
                created_at  TIMESTAMPTZ DEFAULT NOW(),
                UNIQUE (source, chunk_index)
            );
            CREATE INDEX IF NOT EXISTS idx_doc_chunks_embedding
                ON document_chunks USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100);
            """
        )
        conn.commit()
        logger.info("Schema ensured: document_chunks table + ivfflat index")


def upsert_chunks(conn, records: List[dict]) -> int:
    """Upsert chunk records into document_chunks. Returns number of rows inserted."""
    if not records:
        return 0
    rows = [
        (
            r["source"],
            r["chunk_index"],
            r["content"],
            r["content_hash"],
            json.dumps(r.get("metadata", {})),
            r["embedding"],
        )
        for r in records
    ]
    with conn.cursor() as cur:
        execute_values(
            cur,
            """
            INSERT INTO document_chunks (source, chunk_index, content, content_hash, metadata, embedding)
            VALUES %s
            ON CONFLICT (source, chunk_index) DO UPDATE
                SET content = EXCLUDED.content,
                    content_hash = EXCLUDED.content_hash,
                    embedding = EXCLUDED.embedding,
                    created_at = NOW()
            """,
            rows,
            template="(%s, %s, %s, %s, %s::jsonb, %s::vector)",
        )
        conn.commit()
    return len(rows)


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def run_ingestion(docs_dir: Path) -> None:
    if not OPENAI_API_KEY:
        raise EnvironmentError("OPENAI_API_KEY environment variable is not set.")

    client = OpenAI(api_key=OPENAI_API_KEY)
    conn = psycopg2.connect(DATABASE_URL)
    ensure_schema(conn)

    total_chunks = 0
    for doc in load_documents(docs_dir):
        chunks = recursive_split(doc["content"])
        if not chunks:
            continue

        embeddings = generate_embeddings(chunks, client)

        records = [
            {
                "source": doc["source"],
                "chunk_index": idx,
                "content": chunk,
                "content_hash": hashlib.sha256(chunk.encode()).hexdigest(),
                "metadata": {"source_file": doc["source"], "chunk_index": idx},
                "embedding": embedding,
            }
            for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]

        inserted = upsert_chunks(conn, records)
        total_chunks += inserted
        logger.info(f"Upserted {inserted} chunks from '{doc['source']}'")

    conn.close()
    logger.info(f"Ingestion complete. Total chunks upserted: {total_chunks}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    parser = argparse.ArgumentParser(description="ARIA RAG Document Ingestion")
    parser.add_argument(
        "--docs-dir",
        type=Path,
        default=Path("rag/knowledge_base"),
        help="Directory containing technical documents to ingest",
    )
    args = parser.parse_args()
    run_ingestion(args.docs_dir)
