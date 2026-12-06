"""Read text from a PDF or image using PyMuPDF, PaddleOCR, or configured Vision AI."""

import asyncio

from app.ai import extract_text_from_images
from app.config import Settings, get_settings


def _image_mime_type(data: bytes, content_type: str) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return content_type or "image/png"


async def read_document_async(
    data: bytes,
    content_type: str,
    settings: Settings | None = None,
) -> str:
    """Extract text from a PDF or image asynchronously."""
    if content_type == "application/pdf" or data.startswith(b"%PDF-"):
        text, images = await asyncio.to_thread(_read_pdf, data)
        if len(text.strip()) >= 30 or not images:
            return text
        ocr_text = await _ocr_images_async(images, mime_type="image/png", settings=settings)
        return ocr_text or text
    mime_type = _image_mime_type(data, content_type)
    return await _ocr_images_async([data], mime_type=mime_type, settings=settings)


def read_document(
    data: bytes,
    content_type: str,
    settings: Settings | None = None,
) -> str:
    """Synchronous wrapper for reading text from a PDF or image."""
    return asyncio.run(read_document_async(data, content_type, settings=settings))


def _read_pdf(data: bytes) -> tuple[str, list[bytes]]:
    import pymupdf

    document = pymupdf.open(stream=data, filetype="pdf")
    try:
        texts: list[str] = []
        images: list[bytes] = []
        for page in document:
            texts.append(page.get_text())
        combined = "\n".join(texts)
        if len(combined.strip()) >= 30:
            return combined, []
        for page in list(document)[:5]:
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
            images.append(pixmap.tobytes("png"))
        return combined, images
    finally:
        document.close()


async def _ocr_images_async(
    images: list[bytes],
    *,
    mime_type: str,
    settings: Settings | None,
) -> str:
    paddle_text = await asyncio.to_thread(_ocr_with_paddle, images)
    if paddle_text is not None:
        return paddle_text
    active_settings = settings or get_settings()
    ai_text = await extract_text_from_images(active_settings, images, mime_type=mime_type)
    if ai_text is not None:
        return ai_text
    raise RuntimeError(
        "No OCR engine is available. Install PaddleOCR or configure GEMINI_API_KEY or OPENAI_API_KEY."
    )


def _ocr_with_paddle(images: list[bytes]) -> str | None:
    try:
        from paddleocr import PaddleOCR
    except ImportError:
        return None
    engine = PaddleOCR(use_angle_cls=True, lang="en")
    lines: list[str] = []
    for image in images:
        result = _run_paddle(engine, image)
        lines.extend(result)
    return "\n".join(lines)


def _run_paddle(engine: object, image: bytes) -> list[str]:
    if hasattr(engine, "ocr"):
        raw = engine.ocr(image, cls=True)  # type: ignore[attr-defined]
    else:
        raw = engine.predict(image)  # type: ignore[attr-defined]
    lines: list[str] = []
    for block in raw or []:
        if isinstance(block, dict) and "rec_texts" in block:
            lines.extend(str(item) for item in block["rec_texts"])
            continue
        for row in block or []:
            if isinstance(row, (list, tuple)) and len(row) > 1 and row[1]:
                lines.append(str(row[1][0]))
    return lines
