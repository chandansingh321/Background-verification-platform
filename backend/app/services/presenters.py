from datetime import datetime
from typing import Any

from app.domain.phone import format_phone


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def application_view(document: dict[str, Any], *, include_contact: bool) -> dict[str, Any]:
    phone = document["phone"] if include_contact else None
    return {
        "id": document["public_id"],
        "status": document["status"],
        "submitted": document.get("submitted_at") is not None,
        "first_name": document["first_name"],
        "last_name": document["last_name"],
        "email": document["email"] if include_contact else None,
        "phone": format_phone(phone) if phone else phone,
        "decision_comment": document.get("decision_comment") or "",
        "examiner_email": document.get("examiner_email") or "",
        "decided_at": iso(document.get("decided_at")),
        "created_at": iso(document["created_at"]),
        "updated_at": iso(document["updated_at"]),
    }


def document_view(document: dict[str, Any], *, include_analysis: bool) -> dict[str, Any]:
    view = {
        "id": document["public_id"],
        "application_id": document["application_id"],
        "category": document["category"],
        "document_type": document["document_type"],
        "content_type": document["content_type"],
        "size_bytes": document["size_bytes"],
        "original_filename": document["original_filename"],
        "status": document["status"],
        "failure_reason": document.get("failure_reason") or "",
        "examiner_comment": document.get("examiner_comment") or "",
        "examiner_email": document.get("examiner_email") or "",
        "created_at": iso(document["created_at"]),
        "updated_at": iso(document["updated_at"]),
    }
    if include_analysis:
        view["ocr_text"] = document.get("ocr_text") or ""
        view["extracted_fields"] = document.get("extracted_fields") or {}
        view["validation"] = document.get("validation")
        view["ai"] = document.get("ai")
        view["events"] = [
            {"status": event["status"], "at": iso(event["at"])} for event in document.get("events", [])
        ]
    return view


def audit_view(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "action": entry["action"],
        "actor_email": entry["actor_email"],
        "comment": entry.get("comment") or "",
        "document_id": entry.get("document_id") or "",
        "created_at": iso(entry["created_at"]),
    }
