import re

# Indian mobile numbers are what the identity documents in this product use.
_MOBILE = re.compile(r"^(?:\+?91)?([6-9]\d{9})$")


def normalize_phone(value: str) -> str | None:
    compact = re.sub(r"[\s-]", "", value.strip())
    match = _MOBILE.fullmatch(compact)
    if match is None:
        return None
    return f"91{match.group(1)}"


def assemble_phone(country_code: str, national: str) -> str | None:
    """Join an explicit country code with the national number."""
    code = country_code.strip().lstrip("+")
    if not code.isdigit() or not 1 <= len(code) <= 4:
        return None
    digits = re.sub(r"\D", "", national)
    if digits.startswith(code) and len(digits) > len(code) + 5:
        digits = digits[len(code) :]
    if code == "91":
        if not re.fullmatch(r"[6-9]\d{9}", digits):
            return None
    elif not re.fullmatch(r"\d{6,14}", digits):
        return None
    return f"{code}{digits}"


def format_phone(stored: str) -> str:
    """Show the stored digits with a country-code prefix."""
    if stored.startswith("91") and len(stored) == 12:
        return f"+91 {stored[2:]}"
    return f"+{stored}"


def phone_digits(value: str) -> str:
    """Digits only, so a search for '+91 98765' still matches the stored number."""
    return re.sub(r"\D", "", value)


def mask_phone(phone: str) -> str:
    if len(phone) <= 4:
        return "****"
    return f"{'*' * (len(phone) - 4)}{phone[-4:]}"
