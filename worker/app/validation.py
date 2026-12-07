import re
from datetime import UTC, datetime

_KEYWORDS = {
    "aadhaar_card": ("aadhaar", "aadhar", "uidai", "unique identification"),
    "pan_card": ("income tax", "permanent account"),
    "passport": ("passport",),
    "voter_id": ("election", "voter"),
    "driving_licence": ("driving", "licence", "license"),
    "tenth": ("secondary", "matric", "class x", "10th", "high school"),
    "twelfth": ("senior secondary", "class xii", "12th", "intermediate", "higher secondary"),
    "diploma": ("diploma",),
    "graduation": ("bachelor", "graduation", "degree"),
    "post_graduation": ("master", "post graduate", "postgraduate"),
    "phd": ("doctor of philosophy", "phd"),
}


def names_match(expected: str, extracted: str) -> bool:
    left = set(re.findall(r"[a-z]+", expected.lower()))
    right = set(re.findall(r"[a-z]+", extracted.lower()))
    if not left or not right:
        return False
    return left.issubset(right) or right.issubset(left)


def validate_document(
    *,
    category: str,
    document_type: str,
    text: str,
    fields: dict[str, str],
    applicant_name: str,
) -> dict[str, object]:
    findings: list[dict[str, str]] = []
    readable = len(text.strip()) >= 30
    if not readable:
        findings.append(
            {
                "code": "unreadable",
                "severity": "warning",
                "message": "Very little text could be read from this document.",
            }
        )
    extracted_name = fields.get("name", "")
    if category != "education" and not extracted_name:
        findings.append(
            {
                "code": "name_missing",
                "severity": "warning",
                "message": "No applicant name was found.",
            }
        )
    elif extracted_name and not names_match(applicant_name, extracted_name):
        findings.append(
            {
                "code": "name_mismatch",
                "severity": "warning",
                "message": "The extracted name does not match the application.",
            }
        )
    expiry = fields.get("expiry_date", "")
    if expiry and _is_expired(expiry):
        findings.append(
            {
                "code": "expired",
                "severity": "warning",
                "message": "The extracted expiry date is in the past.",
            }
        )
    keywords = _KEYWORDS.get(document_type, ())
    if keywords and not any(word in text.lower() for word in keywords):
        findings.append(
            {
                "code": "type_uncertain",
                "severity": "warning",
                "message": "The text does not clearly match the selected document type.",
            }
        )
    if category == "education" and "passing_year" not in fields and "institution_name" not in fields:
        findings.append(
            {
                "code": "education_incomplete",
                "severity": "warning",
                "message": "Institution or passing year was not found for review.",
            }
        )
    return {"readable": readable, "findings": findings}


def _is_expired(value: str) -> bool:
    for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            parsed = datetime.strptime(value, pattern).replace(tzinfo=UTC)
        except ValueError:
            continue
        return parsed.date() < datetime.now(UTC).date()
    return False
