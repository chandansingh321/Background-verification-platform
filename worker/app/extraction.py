import re

from app.masking import mask_sensitive_text

_LABELS = {
    "name": ("name", "candidate name", "student name"),
    "date_of_birth": ("date of birth", "dob", "birth"),
    "expiry_date": ("date of expiry", "expiry", "expires", "valid till"),
    "institution_name": ("university", "board", "institution", "college", "school"),
}


def extract_fields(category: str, document_type: str, text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    name = _value_after_label(text, _LABELS["name"])
    if name:
        fields["name"] = name
    birth = _date_after_label(text, _LABELS["date_of_birth"])
    if birth:
        fields["date_of_birth"] = birth
    expiry = _date_after_label(text, _LABELS["expiry_date"])
    if expiry:
        fields["expiry_date"] = expiry
    number = _masked_number(text)
    if number:
        fields["document_number"] = number
    if category == "address":
        postal = re.search(r"\b[1-9]\d{5}\b", text)
        if postal:
            fields["postal_code"] = postal.group(0)
        address = _address_block(text)
        if address:
            fields["address"] = address
    if category == "education":
        year = re.search(r"\b(?:19|20)\d{2}\b", text)
        if year:
            fields["passing_year"] = year.group(0)
        institution = _value_after_label(text, _LABELS["institution_name"])
        if institution:
            fields["institution_name"] = institution
        fields["qualification"] = document_type.replace("_", " ")
        certificate = re.search(r"\b(?:certificate|registration|roll)\s*(?:no|number)?[:\s-]*([A-Z0-9/-]{4,})", text, re.I)
        if certificate:
            fields["certificate_number"] = mask_sensitive_text(certificate.group(1))
    return fields


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _value_after_label(text: str, labels: tuple[str, ...]) -> str:
    lines = _lines(text)
    for index, line in enumerate(lines):
        lowered = line.lower()
        for label in labels:
            if label not in lowered:
                continue
            remainder = re.split(label, line, maxsplit=1, flags=re.I)[-1].strip(" :.-")
            if len(remainder) >= 2:
                return remainder[:120]
            if index + 1 < len(lines):
                return lines[index + 1][:120]
    return ""


def _date_after_label(text: str, labels: tuple[str, ...]) -> str:
    window = _value_after_label(text, labels)
    if not window:
        return ""
    match = re.search(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", window)
    return match.group(0) if match else ""


def _masked_number(text: str) -> str:
    aadhaar = re.search(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b", text)
    if aadhaar:
        return mask_sensitive_text(aadhaar.group(0))
    pan = re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", text, re.I)
    if pan:
        return mask_sensitive_text(pan.group(0).upper())
    return ""


def _address_block(text: str) -> str:
    lines = _lines(text)
    for index, line in enumerate(lines):
        if "address" not in line.lower():
            continue
        collected = [re.split(r"address", line, maxsplit=1, flags=re.I)[-1].strip(" :.-")]
        collected.extend(lines[index + 1 : index + 4])
        joined = ", ".join(part for part in collected if part)
        return mask_sensitive_text(joined[:240])
    return ""
