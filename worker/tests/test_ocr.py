import asyncio
from types import SimpleNamespace
from typing import Any

import pymupdf
import pytest

from app import ai, ocr
from app.config import Settings


def _settings(**kwargs: Any) -> Settings:
    return Settings(_env_file=None, **kwargs)


def _scanned_pdf_bytes() -> bytes:
    """Create a 1-page PDF containing only a raster image and no embedded text."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), 0)
    pix.set_rect(pix.irect, (255, 255, 255))
    png_bytes = pix.tobytes("png")

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 150, 150), stream=png_bytes)
    return doc.tobytes()


def _digital_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Income Tax Department\nPermanent Account Number\nName: Chandan Singh\nABCDE1234F",
    )
    return doc.tobytes()


def test_digital_pdf_uses_pymupdf_without_ocr(monkeypatch: Any) -> None:
    called = False

    async def fail_if_called(*args: Any, **kwargs: Any) -> str:
        nonlocal called
        called = True
        return ""

    monkeypatch.setattr(ocr, "_ocr_images_async", fail_if_called)
    text = asyncio.run(
        ocr.read_document_async(
            _digital_pdf_bytes(),
            "application/pdf",
            settings=_settings(gemini_api_key=""),
        )
    )
    assert not called
    assert "Permanent Account Number" in text


def test_scanned_pdf_falls_back_to_gemini_ocr(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    async def fake_gemini_ocr(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
        captured["api_key"] = api_key
        captured["model"] = model
        captured["count"] = len(images)
        captured["mime_type"] = mime_type
        return "Income Tax Department\nName: Chandan Singh"

    monkeypatch.setattr(ocr, "_ocr_with_paddle", lambda _images: None)
    monkeypatch.setitem(ai._VISION_OCR_PROVIDERS, "gemini", fake_gemini_ocr)

    text = asyncio.run(
        ocr.read_document_async(
            _scanned_pdf_bytes(),
            "application/pdf",
            settings=_settings(ai_provider="auto", gemini_api_key="AQ.test-key"),
        )
    )
    assert captured == {
        "api_key": "AQ.test-key",
        "model": "gemini-3.5-flash-lite",
        "count": 1,
        "mime_type": "image/png",
    }
    assert "Chandan Singh" in text


def test_image_upload_detects_jpeg_and_uses_openai_ocr(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    async def fake_openai_ocr(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
        captured["api_key"] = api_key
        captured["model"] = model
        captured["mime_type"] = mime_type
        captured["count"] = len(images)
        return "Government of India\nAadhaar\nName: Chandan Singh"

    monkeypatch.setattr(ocr, "_ocr_with_paddle", lambda _images: None)
    monkeypatch.setitem(ai._VISION_OCR_PROVIDERS, "openai", fake_openai_ocr)

    fake_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    text = asyncio.run(
        ocr.read_document_async(
            fake_jpeg,
            "image/jpeg",
            settings=_settings(ai_provider="openai", openai_api_key="sk-test"),
        )
    )
    assert captured == {
        "api_key": "sk-test",
        "model": "gpt-4o-mini",
        "mime_type": "image/jpeg",
        "count": 1,
    }
    assert "Aadhaar" in text


def test_scanned_pdf_raises_clear_error_when_no_ocr_available(monkeypatch: Any) -> None:
    monkeypatch.setattr(ocr, "_ocr_with_paddle", lambda _images: None)

    with pytest.raises(RuntimeError, match="No OCR engine is available"):
        asyncio.run(
            ocr.read_document_async(
                _scanned_pdf_bytes(),
                "application/pdf",
                settings=_settings(gemini_api_key="", openai_api_key=""),
            )
        )


def test_ocr_gemini_uses_google_genai_parts(monkeypatch: Any) -> None:
    recorded: dict[str, Any] = {}

    class FakeModels:
        async def generate_content(self, *, model: str, contents: list[Any], config: Any) -> Any:
            recorded["model"] = model
            recorded["contents"] = contents
            recorded["config"] = config
            return SimpleNamespace(text="Board of Secondary Education\n2018")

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

    result = asyncio.run(
        ai.extract_text_from_images(
            _settings(gemini_api_key="AQ.client-key"),
            [b"\x89PNG\r\n\x1a\n1234"],
            mime_type="image/png",
        )
    )
    assert result == "Board of Secondary Education\n2018"
    assert recorded["api_key"] == "AQ.client-key"
    assert recorded["model"] == "gemini-3.5-flash-lite"
    assert recorded["closed"] is True
    assert len(recorded["contents"]) == 2


def test_vision_ocr_error_is_wrapped_in_runtime_error(monkeypatch: Any) -> None:
    async def failing_gemini(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
        raise ValueError("secret-should-not-leak")

    monkeypatch.setitem(ai._VISION_OCR_PROVIDERS, "gemini", failing_gemini)

    with pytest.raises(RuntimeError, match="Could not read scanned document with gemini \\(ValueError\\)"):
        asyncio.run(
            ai.extract_text_from_images(
                _settings(gemini_api_key="AQ.client-key"),
                [b"\x89PNG\r\n\x1a\n1234"],
                mime_type="image/png",
            )
        )


def test_vision_ocr_retries_transient_server_error(monkeypatch: Any) -> None:
    class ServerError(Exception):
        status_code = 503

    attempts = 0

    async def flaky_gemini(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ServerError("503 Service Unavailable")
        return "Board of School Education Uttarakhand\n2018"

    monkeypatch.setattr(ai, "_AI_RETRY_BASE_SECONDS", 0.0)
    monkeypatch.setitem(ai._VISION_OCR_PROVIDERS, "gemini", flaky_gemini)

    text = asyncio.run(
        ai.extract_text_from_images(
            _settings(gemini_api_key="AQ.client-key"),
            [b"\x89PNG\r\n\x1a\n1234"],
            mime_type="image/png",
        )
    )
    assert attempts == 2
    assert text == "Board of School Education Uttarakhand\n2018"
