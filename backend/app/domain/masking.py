import re

_AADHAAR = re.compile(r"\b(\d{4})[ -]?(\d{4})[ -]?(\d{4})\b")
_PAN = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b", re.IGNORECASE)


def mask_sensitive_text(value: str) -> str:
    """Remove full identity numbers before anything is stored or sent to a model."""

    def hide_aadhaar(match: re.Match[str]) -> str:
        return f"XXXX-XXXX-{match.group(3)}"

    def hide_pan(match: re.Match[str]) -> str:
        return f"XXXXX{match.group(2)}X"

    masked = _AADHAAR.sub(hide_aadhaar, value)
    return _PAN.sub(hide_pan, masked)
