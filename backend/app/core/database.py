"""
ARIA Database Connection

SQLAlchemy engine and session management.
Designed for TimescaleDB migration in V2 (see ADR-003).
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all ORM models."""
    pass


# Create engine with connection pooling
engine = create_engine(
    settings.database_url,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_pre_ping=True,  # Verify connections before use (handles DB restarts)
    echo=settings.debug,
)

# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session.
    
    Usage:
        @router.get("/endpoint")
        def endpoint(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Initialize database schema from SQL file."""
    import os
    sql_path = os.path.join(os.path.dirname(__file__), "../../../../scripts/init_db.sql")
    
    if not os.path.exists(sql_path):
        logger.warning(f"init_db.sql not found at {sql_path}. Skipping schema initialization.")
        return

    with engine.connect() as conn:
        with open(sql_path, "r") as f:
            sql = f.read()
        conn.execute(text(sql))
        conn.commit()
    logger.info("Database schema initialized successfully.")


def check_db_connection() -> bool:
    """Check if database connection is healthy."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database connection check failed: {e}")
        return False
