import asyncio
import base64
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, Field

from app.config import Settings
from app.masking import mask_sensitive_text

logger = logging.getLogger("worker")

_AI_MAX_ATTEMPTS = 3
_AI_RETRY_BASE_SECONDS = 1.0

_SYSTEM_PROMPT = (
    "You help an examiner review a document. "
    "Reply with JSON keys summary and concerns. "
    "Do not approve or reject. Do not invent identity numbers."
)
_OCR_PROMPT = (
    "Transcribe all readable text from these document images verbatim as plain text. "
    "Keep field labels such as Name, Date of Birth, Address, University, Board, Institution, "
    "Year, Certificate No, and Expiry Date alongside their values. "
    "Do not invent missing text, do not mask numbers, and do not wrap the output in markdown."
)


class _RecommendationPayload(BaseModel):
    summary: str
    concerns: list[str] = Field(default_factory=list)


def _looks_like_gemini_key(api_key: str) -> bool:
    """Detect common Google AI Studio / Gemini key prefixes."""
    return api_key.strip().startswith(("AIza", "AQ."))


def resolve_ai_provider(settings: Settings) -> tuple[str, str, str] | None:
    """Select the active AI provider, API key, and model from settings."""
    provider = (settings.ai_provider or "auto").strip().lower()
    gemini_key = settings.gemini_api_key.strip()
    openai_key = settings.openai_api_key.strip()

    if provider == "none":
        return None
    if provider == "gemini":
        key = gemini_key or (openai_key if _looks_like_gemini_key(openai_key) else "")
        return ("gemini", key, settings.gemini_model) if key else None
    if provider == "openai":
        return ("openai", openai_key, settings.openai_model) if openai_key else None
    if gemini_key:
        return ("gemini", gemini_key, settings.gemini_model)
    if openai_key:
        if _looks_like_gemini_key(openai_key):
            return ("gemini", openai_key, settings.gemini_model)
        return ("openai", openai_key, settings.openai_model)
    return None


async def _call_openai(api_key: str, model: str, user_payload: str) -> str:
    """Request a JSON recommendation from OpenAI."""
    from openai import AsyncOpenAI

    async with AsyncOpenAI(api_key=api_key) as client:
        completion = await client.chat.completions.create(
            model=model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_payload},
            ],
        )
    return completion.choices[0].message.content or "{}"


async def _call_gemini(api_key: str, model: str, user_payload: str) -> str:
    """Request a JSON recommendation from Google Gemini."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    async with client.aio as aclient:
        response = await aclient.models.generate_content(
            model=model,
            contents=user_payload,
            config=types.GenerateContentConfig(
                system_instruction=_SYSTEM_PROMPT,
                temperature=0,
                response_mime_type="application/json",
                response_schema=_RecommendationPayload,
            ),
        )
    return response.text or "{}"


_PROVIDERS: dict[str, Callable[[str, str, str], Awaitable[str]]] = {
    "openai": _call_openai,
    "gemini": _call_gemini,
}


async def _ocr_openai(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
    """Transcribe text from document images using OpenAI Vision."""
    from openai import AsyncOpenAI

    content: list[dict[str, Any]] = [{"type": "text", "text": _OCR_PROMPT}]
    for image in images:
        encoded = base64.b64encode(image).decode("ascii")
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{encoded}"},
            }
        )
    async with AsyncOpenAI(api_key=api_key) as client:
        completion = await client.chat.completions.create(
            model=model,
            temperature=0,
            messages=[{"role": "user", "content": content}],
        )
    return (completion.choices[0].message.content or "").strip()


async def _ocr_gemini(api_key: str, model: str, images: list[bytes], mime_type: str) -> str:
    """Transcribe text from document images using Google Gemini."""
    from google import genai
    from google.genai import types

    contents: list[Any] = [
        types.Part.from_bytes(data=image, mime_type=mime_type)
        for image in images
    ]
    contents.append(_OCR_PROMPT)
    client = genai.Client(api_key=api_key)
    async with client.aio as aclient:
        response = await aclient.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(temperature=0),
        )
    return (response.text or "").strip()


_VISION_OCR_PROVIDERS: dict[str, Callable[[str, str, list[bytes], str], Awaitable[str]]] = {
    "openai": _ocr_openai,
    "gemini": _ocr_gemini,
}


async def _call_with_retries(call: Callable[[], Awaitable[str]], *, provider: str) -> str:
    """Retry transient provider failures such as 503/429 with exponential backoff."""
    for attempt in range(_AI_MAX_ATTEMPTS):
        try:
            return await call()
        except Exception as exc:
            if not _is_retryable(exc) or attempt == _AI_MAX_ATTEMPTS - 1:
                raise
            delay = _AI_RETRY_BASE_SECONDS * (2**attempt)
            logger.warning(
                "Transient AI error for provider %s (%s); retrying in %.1fs",
                provider,
                type(exc).__name__,
                delay,
            )
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


def _is_retryable(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(status, int) and (status == 429 or status >= 500):
        return True
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    return type(exc).__name__ in {
        "ServerError",
        "RateLimitError",
        "InternalServerError",
        "APIConnectionError",
        "APITimeoutError",
    }


async def extract_text_from_images(
    settings: Settings,
    images: list[bytes],
    *,
    mime_type: str = "image/png",
) -> str | None:
    """Extract text from document images via the configured AI provider, or None if unconfigured."""
    if not images:
        return ""
    resolved = resolve_ai_provider(settings)
    if resolved is None:
        return None
    provider, api_key, model = resolved
    try:
        return await _call_with_retries(
            lambda: _VISION_OCR_PROVIDERS[provider](api_key, model, images, mime_type),
            provider=provider,
        )
    except Exception as exc:
        logger.warning("Vision OCR failed for provider %s: %s", provider, type(exc).__name__)
        raise RuntimeError(f"Could not read scanned document with {provider} ({type(exc).__name__}).") from exc


def _parse_recommendation(raw_text: str) -> dict[str, Any]:
    """Normalize provider JSON output into the recommendation schema."""
    parsed = json.loads(raw_text or "{}")
    summary = str(parsed.get("summary") or "Review the extracted fields.")
    raw_concerns = parsed.get("concerns")
    concerns = raw_concerns if isinstance(raw_concerns, list) else []
    return {
        "status": "recommendation",
        "summary": summary[:500],
        "concerns": [str(item)[:200] for item in concerns[:5]],
    }


async def recommend(
    settings: Settings,
    *,
    category: str,
    document_type: str,
    text: str,
    fields: dict[str, str],
    findings: list[dict[str, str]],
) -> dict[str, Any]:
    """AI explains uncertain checks. It never approves or rejects a document."""
    if not findings:
        return {
            "status": "skipped",
            "summary": "The rule checks did not need an extra explanation.",
            "concerns": [],
        }
    resolved = resolve_ai_provider(settings)
    if resolved is None:
        return {
            "status": "skipped",
            "summary": "AI analysis was not run because no API key is configured.",
            "concerns": [],
        }
    provider, api_key, model = resolved
    safe_text = mask_sensitive_text(text)[:1500]
    user_payload = json.dumps(
        {
            "category": category,
            "document_type": document_type,
            "fields": fields,
            "findings": findings,
            "text_excerpt": safe_text,
        }
    )
    try:
        raw_content = await _call_with_retries(
            lambda: _PROVIDERS[provider](api_key, model, user_payload),
            provider=provider,
        )
        return _parse_recommendation(raw_content)
    except Exception as exc:
        logger.warning("AI analysis failed for provider %s: %s", provider, type(exc).__name__)
        return {
            "status": "uncertain",
            "summary": "AI analysis was unavailable. An examiner should review this document.",
            "concerns": [],
        }
