import logging
import sys

from app.config.settings import Settings
from app.core.logging import JsonFormatter, redact_sensitive_text


def test_redact_sensitive_text_hides_mongodb_credentials() -> None:
    rendered = redact_sensitive_text("failed mongodb://user:secret@localhost:27017/db")

    assert "secret" not in rendered
    assert "mongodb://***" in rendered


def test_json_formatter_redacts_exception_text() -> None:
    formatter = JsonFormatter()
    try:
        raise RuntimeError("connect mongodb://admin:secret@db.internal/documents")
    except RuntimeError:
        record = logging.LogRecord(
            name="app.test",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="database error",
            args=(),
            exc_info=sys.exc_info(),
        )
    rendered = formatter.format(record)

    assert "secret" not in rendered
    assert "mongodb://***" in rendered


def test_cors_origins_are_split_and_trimmed() -> None:
    settings = Settings(cors_origins="http://localhost:5173, http://127.0.0.1:5173")

    assert settings.cors_origin_list == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
