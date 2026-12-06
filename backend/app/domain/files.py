"""Trust file bytes, not the name the browser sent."""

PDF = "application/pdf"
JPEG = "image/jpeg"
PNG = "image/png"

EXTENSIONS = {PDF: ".pdf", JPEG: ".jpg", PNG: ".png"}


def detect_content_type(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    return None


def extension_for(content_type: str) -> str:
    return EXTENSIONS[content_type]


def display_filename(original_name: str) -> str:
    """Keep a short label for the examiner. The stored object name is generated."""
    base = original_name.replace("\\", "/").rsplit("/", maxsplit=1)[-1].strip()
    cleaned = "".join(character for character in base if character.isprintable())
    return cleaned[:120] or "document"
