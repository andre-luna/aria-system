"""
ARIA Backend Configuration

Uses Pydantic Settings for type-safe, environment-variable-driven configuration.
All settings can be overridden via environment variables or a .env file.
"""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    # Application
    app_name: str = "ARIA - Autonomous Reliability & Intelligence Analytics"
    app_version: str = "1.0.0"
    debug: bool = Field(default=False, description="Enable debug mode")
    environment: str = Field(default="development", description="deployment environment")

    # API
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"],
        description="Allowed CORS origins"
    )

    # Database
    database_url: str = Field(
        default="postgresql://aria:aria_password@localhost:5432/aria_db",
        description="PostgreSQL connection URL"
    )
    db_pool_size: int = Field(default=10, description="Database connection pool size")
    db_max_overflow: int = Field(default=20, description="Max pool overflow connections")

    # ML Models
    model_path: str = Field(
        default="ml/models/isolation_forest_v1.pkl",
        description="Path to trained Isolation Forest model"
    )
    scaler_path: str = Field(
        default="ml/models/scaler_v1.pkl",
        description="Path to fitted StandardScaler"
    )
    feature_config_path: str = Field(
        default="ml/models/feature_config.json",
        description="Path to feature configuration JSON"
    )
    anomaly_threshold: float = Field(
        default=0.5,
        description="Normalized anomaly score threshold (0.0-1.0)"
    )
    high_confidence_threshold: float = Field(
        default=0.75,
        description="High-confidence anomaly threshold"
    )

    # Observability
    log_level: str = Field(default="INFO", description="Logging level")
    enable_metrics: bool = Field(default=True, description="Enable Prometheus metrics")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
