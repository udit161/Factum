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

    APP_NAME: str = "Factum"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    CORS_ORIGINS: str = ""

    DATABASE_URL: str = "sqlite:///./arbitrate_ai.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_REQUIRED: bool = False
    REDIS_QUEUE_ENABLED: bool = True
    WEBHOOK_RATE_LIMIT_PER_MIN: int = 60
    SIMULATOR_RATE_LIMIT_PER_MIN: int = 30

    # Security & Encryption
    GATEWAY_MASTER_KEY: str = "dev-only-32-byte-master-key-change-me!"
    ENCRYPTION_MASTER_KEY: str = ""
    WEBHOOK_HMAC_SECRET: str = "whsec_dev_arbitrate_ai_secret_key"
    JWT_SECRET_KEY: str = ""
    JWT_ACCESS_EXPIRE_MINUTES: int = 120
    JWT_REFRESH_EXPIRE_MINUTES: int = 10080

    # Gemini AI
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Apache Kafka (KRaft) settings
    KAFKA_ENABLED: bool = False
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_CONSUMER_GROUP: str = "arbitrate-ai-arbitrator"
    KAFKA_TOPIC_DISPUTES_OPENED: str = "disputes.opened"
    KAFKA_TOPIC_EVIDENCE_COLLECTED: str = "evidence.collected"
    KAFKA_TOPIC_REBUTTALS_DRAFTED: str = "rebuttals.drafted"
    KAFKA_TOPIC_DISPUTES_DLQ: str = "disputes.dlq"

    # Representment packet storage
    PACKET_STORAGE_DIR: str = "./storage/packets"

    # Arbitration thresholds & LLM runtime configuration
    ARBITRATION_HIGH_CONTRADICTION_THRESHOLD: float = 0.70
    ARBITRATION_MODERATE_CONTRADICTION_THRESHOLD: float = 0.40
    ARBITRATION_MIN_GROUNDED_FACTS: int = 1
    ARBITRATION_LLM_TEMPERATURE: float = 0.1
    ARBITRATION_LLM_MAX_TOKENS: int = 1200

    def model_post_init(self, __context) -> None:
        if not self.ENCRYPTION_MASTER_KEY:
            self.ENCRYPTION_MASTER_KEY = self.GATEWAY_MASTER_KEY
        if not self.JWT_SECRET_KEY:
            self.JWT_SECRET_KEY = "dev-only-jwt-secret-change-me!"

        if self.ENVIRONMENT.strip().lower() == "production":
            dev_defaults = {
                "ENCRYPTION_MASTER_KEY": "dev-only-32-byte-master-key-change-me!",
                "GATEWAY_MASTER_KEY": "dev-only-32-byte-master-key-change-me!",
                "JWT_SECRET_KEY": "dev-only-jwt-secret-change-me!",
                "WEBHOOK_HMAC_SECRET": "whsec_dev_arbitrate_ai_secret_key",
            }
            for field_name, default_val in dev_defaults.items():
                if getattr(self, field_name) == default_val:
                    raise ValueError(f"{field_name} must be overridden in production environment")

    @property
    def allowed_origins_list(self) -> List[str]:
        raw = self.CORS_ORIGINS or self.ALLOWED_ORIGINS
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def cors_origin_list(self) -> List[str]:
        return self.allowed_origins_list


@lru_cache
def get_settings() -> Settings:
    return Settings()
