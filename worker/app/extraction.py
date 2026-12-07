import re

from app.masking import mask_sensitive_text

_LABELS = {
    "name": ("candidate name", "student name", "applicant name", "full name", "name"),
    "date_of_birth": ("date of birth", "dob", "birth"),
    "expiry_date": ("date of expiry", "expiry date", "expiry", "expires", "valid till"),
    "institution_name": ("university", "board", "institution", "college", "school"),
}
_DISALLOWED_NAME_PREFIXES = (
    "father",
    "mother",
    "husband",
    "wife",
    "guardian",
    "spouse",
    "school",
    "college",
    "institution",
    "university",
    "board",
    "subject",
    "exam",
    "course",
)
_NON_PERSON_TOKENS = {
    "aadhaar",
    "aadhar",
    "address",
    "authority",
    "birth",
    "board",
    "card",
    "certificate",
    "college",
    "date",
    "department",
    "dob",
    "driving",
    "election",
    "examination",
    "female",
    "government",
    "high",
    "identification",
    "identity",
    "income",
    "india",
    "issued",
    "licence",
    "license",
    "male",
    "marksheet",
    "number",
    "pan",
    "passport",
    "permanent",
    "republic",
    "school",
    "secondary",
    "tax",
    "unique",
    "university",
    "uidai",
    "voter",
    "year",
}


def extract_fields(category: str, document_type: str, text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    name = _extract_name(category, text)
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
        year = _extract_passing_year(text)
        if year:
            fields["passing_year"] = year
        institution = _extract_institution(text)
        if institution:
            fields["institution_name"] = institution
        fields["qualification"] = document_type.replace("_", " ")
        certificate = _extract_certificate_number(text)
        if certificate:
            fields["certificate_number"] = mask_sensitive_text(certificate)
    return fields


def _extract_certificate_number(text: str) -> str:
    for prefix in ("certificate", "registration", "roll", "serial"):
        match = re.search(
            rf"\b{prefix}\s*(?:s\.?\s*no\.?|sr\.?\s*no\.?|no\.?|number|#)\s*[:.-]?\s*"
            r"([A-Z0-9/-]*\d[A-Z0-9/-]{2,})",
            text,
            re.I,
        )
        if match:
            return match.group(1)
    return ""


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _looks_like_person_name(value: str) -> bool:
    cleaned = re.sub(r"[^A-Za-z.\s]", " ", value).strip()
    words = [word for word in cleaned.split() if len(word.strip(".")) >= 2]
    if not (1 <= len(words) <= 5):
        return False
    if any(any(ch.isdigit() for ch in token) for token in value.split()):
        return False
    lowered_words = {word.strip(".").lower() for word in words}
    if lowered_words & _NON_PERSON_TOKENS:
        return False
    return "/" not in value and "of the" not in value.lower()


def _extract_name(category: str, text: str) -> str:
    lines = _lines(text)
    for index, line in enumerate(lines):
        lowered = line.lower()
        for label in _LABELS["name"]:
            if label == "name" and any(prefix in lowered for prefix in _DISALLOWED_NAME_PREFIXES):
                continue
            match = re.match(rf"^(?:.*\b)?{re.escape(label)}\b\s*[:.-]+\s*(.+)$", line, re.I)
            if match:
                candidate = match.group(1).strip(" :.-")
                if len(candidate) >= 2 and "of the" not in candidate.lower():
                    return candidate[:120]
            if re.fullmatch(rf"{re.escape(label)}\s*[:.-]*", line, re.I) and index + 1 < len(lines):
                candidate = lines[index + 1].strip(" :.-")
                if _looks_like_person_name(candidate):
                    return candidate[:120]

    if category in {"identity", "address"}:
        for index, line in enumerate(lines):
            if re.search(r"\b(?:dob|date of birth|year of birth|yob)\b", line, re.I):
                for offset in range(1, min(4, index + 1)):
                    prev_index = index - offset
                    if prev_index > 0 and any(prefix in lines[prev_index - 1].lower() for prefix in ("father", "mother", "husband", "wife", "guardian", "spouse")):
                        continue
                    candidate = lines[prev_index].strip(" :.-")
                    if _looks_like_person_name(candidate):
                        return candidate[:120]

    # Marksheet phrasing such as "according to the Board's record / CHANDAN SINGH / Son/Daughter of..."
    for index, line in enumerate(lines):
        board_record = re.search(r"board'?s?\s+record\s*[:,-]?\s*(.+)$", line, re.I)
        if board_record:
            candidate = board_record.group(1).strip(" :.-")
            if _looks_like_person_name(candidate):
                return candidate[:120]
        if re.search(r"\b(?:son/daughter|s/o|d/o|w/o)\b", line, re.I):
            for offset in range(1, min(4, index + 1)):
                candidate = lines[index - offset].strip(" :.-")
                if _looks_like_person_name(candidate):
                    return candidate[:120]
    return ""


def _extract_passing_year(text: str) -> str:
    labeled = re.search(
        r"\b(?:passing\s*year|year\s*of\s*passing|examination|passed\s+in|march|april|may|june)\b[^0-9\n]{0,20}((?:19|20)\d{2})\b",
        text,
        re.I,
    )
    if labeled:
        return labeled.group(1)
    # Skip full dd/mm/yyyy dates such as DOB when falling back.
    stripped = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}\b", " ", text)
    year = re.search(r"\b(?:19|20)\d{2}\b", stripped)
    return year.group(0) if year else ""


def _extract_institution(text: str) -> str:
    lines = _lines(text)
    for index, line in enumerate(lines):
        for label in _LABELS["institution_name"]:
            # Explicit "University: ..." or "School: ..." label.
            match = re.match(rf"^{re.escape(label)}\s*[:.-]+\s*(.+)$", line, re.I)
            if match and len(match.group(1).strip()) >= 2:
                return match.group(1).strip()[:120]
            # Full board/university heading such as "BOARD OF SCHOOL EDUCATION UTTARAKHAND".
            if re.search(rf"\b{re.escape(label)}\b", line, re.I) and label in {"university", "board"}:
                if not re.search(r"\brecord\b", line, re.I) and len(line) >= 6:
                    return line[:120]
        if re.search(r"\bfrom\s+(?:school|college|institution)\b", line, re.I):
            remainder = re.split(r"\bfrom\s+(?:school|college|institution)\b", line, maxsplit=1, flags=re.I)[-1].strip(" :.-")
            if len(remainder) >= 4:
                return remainder[:120]
            if index + 1 < len(lines):
                return lines[index + 1][:120]
    return _value_after_label(text, _LABELS["institution_name"])


def _value_after_label(text: str, labels: tuple[str, ...]) -> str:
    lines = _lines(text)
    for index, line in enumerate(lines):
        lowered = line.lower()
        for label in labels:
            if not re.search(rf"\b{re.escape(label)}\b", lowered):
                continue
            remainder = re.split(rf"\b{re.escape(label)}\b", line, maxsplit=1, flags=re.I)[-1].strip(" :.-")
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
