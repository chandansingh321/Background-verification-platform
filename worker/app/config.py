from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV = Path(__file__).resolve().parents[2] / "backend" / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_BACKEND_ENV), extra="ignore")

    environment: str = "development"
    storage_backend: str = ""
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "document_verification"
    mongodb_server_selection_timeout_ms: int = 2000
    local_storage_dir: str = "data/documents"
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/"
    rabbitmq_queue: str = "document.process"
    rabbitmq_dlq: str = "document.process.dlq"
    rabbitmq_prefetch: int = 1
    rabbitmq_retry_limit: int = 3
    worker_count: int = 2
    ai_provider: str = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    log_level: str = "INFO"

    @field_validator("ai_provider")
    @classmethod
    def validate_ai_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"", "auto", "openai", "gemini", "none"}:
            raise ValueError("AI_PROVIDER must be auto, openai, gemini, or none.")
        return normalized or "auto"

    @property
    def storage_root(self) -> Path:
        root = Path(self.local_storage_dir)
        if root.is_absolute():
            return root
        return Path(__file__).resolve().parents[2] / "backend" / root

    @property
    def uses_s3(self) -> bool:
        # Keep this in step with the API: local environments stay on disk.
        choice = self.storage_backend.strip().lower()
        if choice == "local":
            return False
        if choice == "s3":
            return True
        return self.environment.strip().lower() not in {"local", "development", "dev"}


def get_settings() -> Settings:
    return Settings()
