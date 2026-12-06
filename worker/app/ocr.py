"""Read text from a PDF or image. PaddleOCR is used when it is installed."""


def read_document(data: bytes, content_type: str) -> str:
    if content_type == "application/pdf" or data.startswith(b"%PDF-"):
        text, images = _read_pdf(data)
        if len(text.strip()) >= 30:
            return text
        if not images:
            return text
        return _ocr_images(images) or text
    return _ocr_images([data])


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


def _ocr_images(images: list[bytes]) -> str:
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError("PaddleOCR is not installed, so this image could not be read.") from exc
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
