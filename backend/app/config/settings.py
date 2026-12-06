from functools import lru_cache
import logging

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Values that change between machines. Defaults match a local setup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Document Verification API"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    log_level: str = "INFO"
    log_json: bool = False

    # Comma-separated so a plain .env file does not need JSON syntax.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "document_verification"
    mongodb_server_selection_timeout_ms: int = 2000

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 480
    upload_token_hours: int = 24
    preview_token_minutes: int = 5
    public_api_base_url: str = "http://127.0.0.1:8000"

    admin_email: str = "admin@example.com"
    admin_password: str = "ChangeMe123!"
    admin_name: str = "Chief Examiner"

    otp_expire_minutes: int = 5
    otp_request_limit: int = 5
    otp_request_window_minutes: int = 15
    otp_max_attempts: int = 5

    max_upload_bytes: int = 10 * 1024 * 1024

    # Empty follows ENVIRONMENT: local and development use disk, every other value uses S3.
    storage_backend: str = ""
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    s3_presign_seconds: int = 300
    local_storage_dir: str = "data/documents"

    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    rabbitmq_queue: str = "document.process"
    rabbitmq_dlq: str = "document.process.dlq"
    rabbitmq_prefetch: int = 1
    rabbitmq_retry_limit: int = 3
    outbox_relay_seconds: int = 5
    worker_count: int = 2

    ai_provider: str = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in logging.getLevelNamesMapping():
            raise ValueError("LOG_LEVEL must be a standard Python logging level.")
        return normalized

    @field_validator("environment", "storage_backend")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("storage_backend")
    @classmethod
    def validate_storage_backend(cls, value: str) -> str:
        if value not in {"", "local", "s3"}:
            raise ValueError("STORAGE_BACKEND must be local, s3, or empty.")
        return value

    @field_validator("ai_provider")
    @classmethod
    def validate_ai_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"", "auto", "openai", "gemini", "none"}:
            raise ValueError("AI_PROVIDER must be auto, openai, gemini, or none.")
        return normalized or "auto"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def docs_enabled(self) -> bool:
        # Interactive API docs expose the route map. Keep them off in production.
        return self.environment.lower() != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
