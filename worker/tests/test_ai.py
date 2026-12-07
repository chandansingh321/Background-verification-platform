import asyncio
import json
from types import SimpleNamespace
from typing import Any

from app import ai
from app.config import Settings


def _settings(**kwargs: Any) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_resolve_ai_provider_modes() -> None:
    assert ai.resolve_ai_provider(_settings(ai_provider="auto", gemini_api_key="", openai_api_key="")) is None
    assert ai.resolve_ai_provider(_settings(ai_provider="none", gemini_api_key="AQ.test", openai_api_key="sk-test")) is None
    assert ai.resolve_ai_provider(_settings(ai_provider="auto", gemini_api_key="AQ.test")) == (
        "gemini",
        "AQ.test",
        "gemini-3.5-flash-lite",
    )
    assert ai.resolve_ai_provider(_settings(ai_provider="auto", openai_api_key="sk-test")) == (
        "openai",
        "sk-test",
        "gpt-4o-mini",
    )
    assert ai.resolve_ai_provider(_settings(ai_provider="auto", openai_api_key="AIzaTestKey")) == (
        "gemini",
        "AIzaTestKey",
        "gemini-3.5-flash-lite",
    )
    assert ai.resolve_ai_provider(
        _settings(ai_provider="openai", gemini_api_key="AQ.test", openai_api_key="sk-test")
    ) == ("openai", "sk-test", "gpt-4o-mini")
    assert ai.resolve_ai_provider(
        _settings(ai_provider="gemini", gemini_api_key="AQ.test", openai_api_key="sk-test")
    ) == ("gemini", "AQ.test", "gemini-3.5-flash-lite")


def test_recommend_skips_without_findings_or_key() -> None:
    no_findings = asyncio.run(
        ai.recommend(
            _settings(gemini_api_key="AQ.test"),
            category="identity",
            document_type="passport",
            text="Passport sample",
            fields={},
            findings=[],
        )
    )
    assert no_findings["status"] == "skipped"

    no_key = asyncio.run(
        ai.recommend(
            _settings(gemini_api_key="", openai_api_key=""),
            category="identity",
            document_type="passport",
            text="Passport sample",
            fields={},
            findings=[{"code": "type_uncertain", "message": "Check document type."}],
        )
    )
    assert no_key["status"] == "skipped"


def test_recommend_uses_gemini_and_masks_sensitive_text(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    async def fake_gemini(api_key: str, model: str, user_payload: str) -> str:
        captured["api_key"] = api_key
        captured["model"] = model
        captured["payload"] = json.loads(user_payload)
        return json.dumps(
            {
                "summary": "Document type could not be confirmed automatically.",
                "concerns": ["Missing passport header", "Verify name manually"],
            }
        )

    monkeypatch.setitem(ai._PROVIDERS, "gemini", fake_gemini)

    result = asyncio.run(
        ai.recommend(
            _settings(ai_provider="auto", gemini_api_key="AQ.fake-key", gemini_model="gemini-3.5-flash-lite"),
            category="identity",
            document_type="passport",
            text="Aadhaar 1234 5678 9012 Asha Verma",
            fields={"name": "Asha Verma"},
            findings=[{"code": "type_uncertain", "message": "Check document type."}],
        )
    )

    assert captured["api_key"] == "AQ.fake-key"
    assert captured["model"] == "gemini-3.5-flash-lite"
    assert "5678" not in captured["payload"]["text_excerpt"]
    assert result == {
        "status": "recommendation",
        "summary": "Document type could not be confirmed automatically.",
        "concerns": ["Missing passport header", "Verify name manually"],
    }


def test_recommend_uses_openai_and_handles_errors(monkeypatch: Any) -> None:
    async def fake_openai(api_key: str, model: str, user_payload: str) -> str:
        assert api_key == "sk-fake"
        assert model == "gpt-4o-mini"
        return json.dumps({"summary": "Check DOB field.", "concerns": ["Unclear date"]})

    monkeypatch.setitem(ai._PROVIDERS, "openai", fake_openai)

    result = asyncio.run(
        ai.recommend(
            _settings(ai_provider="openai", openai_api_key="sk-fake"),
            category="identity",
            document_type="aadhaar_card",
            text="Sample text",
            fields={},
            findings=[{"code": "dob_missing", "message": "Date of birth not found."}],
        )
    )
    assert result["status"] == "recommendation"
    assert result["summary"] == "Check DOB field."
    assert result["concerns"] == ["Unclear date"]

    async def failing_gemini(api_key: str, model: str, user_payload: str) -> str:
        raise RuntimeError("network error")

    monkeypatch.setitem(ai._PROVIDERS, "gemini", failing_gemini)

    fallback = asyncio.run(
        ai.recommend(
            _settings(ai_provider="gemini", gemini_api_key="AQ.fake-key"),
            category="identity",
            document_type="aadhaar_card",
            text="Sample text",
            fields={},
            findings=[{"code": "dob_missing", "message": "Date of birth not found."}],
        )
    )
    assert fallback == {
        "status": "uncertain",
        "summary": "AI analysis was unavailable. An examiner should review this document.",
        "concerns": [],
    }


def test_call_gemini_uses_google_genai_client(monkeypatch: Any) -> None:
    recorded: dict[str, Any] = {}

    class FakeModels:
        async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
            recorded["model"] = model
            recorded["contents"] = contents
            recorded["config"] = config
            return SimpleNamespace(text='{"summary": "Looks good to review.", "concerns": []}')

    class FakeAio:
        def __init__(self) -> None:
            self.models = FakeModels()

        async def __aenter__(self) -> "FakeAio":
            return self

        async def __aexit__(self, *args: object) -> None:
            recorded["closed"] = True

    class FakeClient:
        def __init__(self, *, api_key: str) -> None:
            recorded["api_key"] = api_key
            self.aio = FakeAio()

    import google.genai

    monkeypatch.setattr(google.genai, "Client", FakeClient)

    raw = asyncio.run(ai._call_gemini("AQ.client-key", "gemini-3.5-flash-lite", '{"ping": true}'))
    assert recorded["api_key"] == "AQ.client-key"
    assert recorded["model"] == "gemini-3.5-flash-lite"
    assert recorded["closed"] is True
    assert json.loads(raw) == {"summary": "Looks good to review.", "concerns": []}


def test_recommend_retries_transient_server_error(monkeypatch: Any) -> None:
    class ServerError(Exception):
        status_code = 503

    attempts = 0

    async def flaky_gemini(api_key: str, model: str, user_payload: str) -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ServerError("503 Service Unavailable")
        return json.dumps({"summary": "Recovered after retry.", "concerns": ["Check board name"]})

    monkeypatch.setattr(ai, "_AI_RETRY_BASE_SECONDS", 0.0)
    monkeypatch.setitem(ai._PROVIDERS, "gemini", flaky_gemini)

    result = asyncio.run(
        ai.recommend(
            _settings(ai_provider="gemini", gemini_api_key="AQ.fake-key"),
            category="education",
            document_type="tenth",
            text="Sample text",
            fields={},
            findings=[{"code": "type_uncertain", "message": "Check document type."}],
        )
    )
    assert attempts == 3
    assert result == {
        "status": "recommendation",
        "summary": "Recovered after retry.",
        "concerns": ["Check board name"],
    }
