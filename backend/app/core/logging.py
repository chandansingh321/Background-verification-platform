import json
import logging
import re
import sys
from datetime import UTC, datetime

from app.config.settings import Settings

# Driver errors sometimes embed the full MongoDB URI, including a password.
_MONGODB_URI = re.compile(r"mongodb(?:\+srv)?://\S+", re.IGNORECASE)
_REQUEST_FIELDS = ("request_id", "method", "path", "status_code", "duration_ms")


def redact_sensitive_text(value: str) -> str:
    return _MONGODB_URI.sub("mongodb://***", value)


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )

    def format(self, record: logging.LogRecord) -> str:
        rendered = super().format(record)
        extras = [
            f"{key}={record.__dict__[key]}"
            for key in _REQUEST_FIELDS
            if record.__dict__.get(key) is not None
        ]
        if extras:
            rendered = f"{rendered} {' '.join(extras)}"
        return redact_sensitive_text(rendered)


class JsonFormatter(logging.Formatter):
    """One JSON object per line when LOG_JSON=true."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in _REQUEST_FIELDS:
            value = record.__dict__.get(key)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return redact_sensitive_text(json.dumps(payload, default=str))


def configure_logging(settings: Settings) -> None:
    logger = logging.getLogger("app")
    logger.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if settings.log_json else TextFormatter())
    logger.addHandler(handler)
    logger.setLevel(settings.log_level)
    # Keep application logs on this logger so uvicorn can format its own.
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    if name == "app" or name.startswith("app."):
        return logging.getLogger(name)
    return logging.getLogger(f"app.{name}")
