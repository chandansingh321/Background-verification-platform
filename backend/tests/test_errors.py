import pytest
from fastapi import FastAPI, Query
from fastapi.testclient import TestClient

from app.config.database import mongo
from app.core.exceptions import AppError, sanitize_validation_errors
from app.main import create_app


def test_sanitize_validation_errors_drops_submitted_values() -> None:
    errors = sanitize_validation_errors(
        [
            {
                "type": "string_too_short",
                "loc": ("query", "secret"),
                "msg": "String should have at least 8 characters",
                "input": "short",
            }
        ]
    )

    assert errors == [
        {
            "type": "string_too_short",
            "loc": ["query", "secret"],
            "msg": "String should have at least 8 characters",
        }
    ]
    assert "input" not in errors[0]


def test_validation_response_does_not_echo_input(monkeypatch: pytest.MonkeyPatch) -> None:
    async def noop() -> None:
        return None

    monkeypatch.setattr(mongo, "connect", noop)
    monkeypatch.setattr(mongo, "close", noop)
    application: FastAPI = create_app()

    @application.get("/probe")
    def probe(secret: str = Query(min_length=8)) -> dict[str, str]:
        return {"secret": secret}

    with TestClient(application) as client:
        response = client.get("/probe", params={"secret": "short"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert all("input" not in issue for issue in body["error"]["details"])
    # The error type name contains "short"; the submitted value must still be absent.
    assert "short" not in response.text.replace("string_too_short", "")


def test_app_error_returns_its_public_message(monkeypatch: pytest.MonkeyPatch) -> None:
    async def noop() -> None:
        return None

    monkeypatch.setattr(mongo, "connect", noop)
    monkeypatch.setattr(mongo, "close", noop)
    application = create_app()

    @application.get("/expected")
    def expected() -> dict[str, str]:
        raise AppError("The document is missing.", status_code=404, code="not_found")

    with TestClient(application) as client:
        response = client.get("/expected")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "The document is missing.",
        }
    }


def test_unhandled_error_hides_exception_text(monkeypatch: pytest.MonkeyPatch) -> None:
    async def noop() -> None:
        return None

    monkeypatch.setattr(mongo, "connect", noop)
    monkeypatch.setattr(mongo, "close", noop)
    application = create_app()

    @application.get("/boom")
    def boom() -> dict[str, str]:
        raise RuntimeError("mongodb://admin:secret@localhost/db")

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text
