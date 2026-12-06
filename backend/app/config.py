from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Arbitrate AI"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    DATABASE_URL: str = "sqlite:///./arbitrate_ai.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    ENCRYPTION_MASTER_KEY: str = "dev-only-32-byte-master-key-change-me!"
    WEBHOOK_HMAC_SECRET: str = "whsec_dev_arbitrate_ai_secret_key"

    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Arbitration thresholds & LLM runtime configuration
    ARBITRATION_HIGH_CONTRADICTION_THRESHOLD: float = 0.70
    ARBITRATION_MODERATE_CONTRADICTION_THRESHOLD: float = 0.40
    ARBITRATION_MIN_GROUNDED_FACTS: int = 1
    ARBITRATION_LLM_TEMPERATURE: float = 0.1
    ARBITRATION_LLM_MAX_TOKENS: int = 1200

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
