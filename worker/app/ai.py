import json
from typing import Any

from app.config import Settings
from app.masking import mask_sensitive_text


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
    if not settings.openai_api_key:
        return {
            "status": "skipped",
            "summary": "AI analysis was not run because no API key is configured.",
            "concerns": [],
        }
    safe_text = mask_sensitive_text(text)[:1500]
    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key)
        completion = await client.chat.completions.create(
            model=settings.openai_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You help an examiner review a document. "
                        "Reply with JSON keys summary and concerns. "
                        "Do not approve or reject. Do not invent identity numbers."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "category": category,
                            "document_type": document_type,
                            "fields": fields,
                            "findings": findings,
                            "text_excerpt": safe_text,
                        }
                    ),
                },
            ],
        )
        content = completion.choices[0].message.content or "{}"
        parsed = json.loads(content)
        summary = str(parsed.get("summary") or "Review the extracted fields.")
        concerns = parsed.get("concerns") if isinstance(parsed.get("concerns"), list) else []
        return {
            "status": "recommendation",
            "summary": summary[:500],
            "concerns": [str(item)[:200] for item in concerns[:5]],
        }
    except Exception:
        return {
            "status": "uncertain",
            "summary": "AI analysis was unavailable. An examiner should review this document.",
            "concerns": [],
        }
