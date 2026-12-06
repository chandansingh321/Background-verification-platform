import re

_AADHAAR = re.compile(r"\b(\d{4})[ -]?(\d{4})[ -]?(\d{4})\b")
_PAN = re.compile(r"\b([A-Z]{5})(\d{4})([A-Z])\b", re.IGNORECASE)


def mask_sensitive_text(value: str) -> str:
    masked = _AADHAAR.sub(lambda match: f"XXXX-XXXX-{match.group(3)}", value)
    return _PAN.sub(lambda match: f"XXXXX{match.group(2)}X", masked)
