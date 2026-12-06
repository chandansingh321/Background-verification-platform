import asyncio
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pymongo import AsyncMongoClient

from app.ai import recommend
from app.config import Settings, get_settings
from app.extraction import extract_fields
from app.masking import mask_sensitive_text
from app.ocr import read_document_async
from app.validation import validate_document

logger = logging.getLogger("worker")

IN_PROGRESS = {"UPLOADED", "QUEUED", "PROCESSING", "OCR_COMPLETED", "VALIDATION_COMPLETED"}
TERMINAL = {"READY", "NEEDS_REVIEW", "VERIFIED", "REJECTED"}


def _storage_path(settings: Settings, key: str) -> Path:
    root = settings.storage_root.resolve()
    candidate = (root / key).resolve()
    if candidate != root and not candidate.is_relative_to(root):
        raise ValueError("Invalid storage key")
    return candidate


async def _read_bytes(settings: Settings, key: str) -> bytes:
    if settings.uses_s3:
        if not (settings.aws_s3_bucket and settings.aws_access_key_id and settings.aws_secret_access_key):
            raise RuntimeError("S3 storage is not configured")
        import boto3

        client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
        response = await asyncio.to_thread(client.get_object, Bucket=settings.aws_s3_bucket, Key=key)
        return response["Body"].read()
    return await asyncio.to_thread(_storage_path(settings, key).read_bytes)


async def _removed(database: Any, payload: dict[str, Any]) -> bool:
    document_id = payload.get("document_id")
    if not document_id:
        return False
    cancelled = await database.outbox.find_one(
        {"payload.document_id": document_id, "status": "cancelled"}
    )
    return cancelled is not None


async def process_payload(database: Any, payload: dict[str, Any]) -> None:
    settings = get_settings()
    document = await database.documents.find_one({"public_id": payload["document_id"]})
    if document is None:
        if await _removed(database, payload):
            return
        raise RuntimeError("Document is not stored yet")
    if document["status"] in TERMINAL:
        return
    if not await _set_status(database, document["public_id"], "PROCESSING", {}):
        return
    now = datetime.now(UTC)
    application = await database.applications.find_one({"public_id": document["application_id"]})
    applicant_name = ""
    if application is not None:
        applicant_name = f"{application['first_name']} {application['last_name']}"
        if application["status"] not in {"APPROVED", "REJECTED"}:
            await database.applications.update_one(
                {"public_id": application["public_id"]},
                {"$set": {"status": "PROCESSING", "updated_at": now}},
            )
    try:
        data = await _read_bytes(settings, document["storage_key"])
        text = await read_document_async(data, document["content_type"], settings=settings)
        # Field extraction masks identity numbers. The saved text is masked too.
        fields = extract_fields(document["category"], document["document_type"], text)
        masked = mask_sensitive_text(text)
        if not await _set_status(database, document["public_id"], "OCR_COMPLETED", {"ocr_text": masked}):
            return
        validation = validate_document(
            category=document["category"],
            document_type=document["document_type"],
            text=masked,
            fields=fields,
            applicant_name=applicant_name,
        )
        if not await _set_status(
            database,
            document["public_id"],
            "VALIDATION_COMPLETED",
            {"extracted_fields": fields, "validation": validation},
        ):
            return
        findings = validation["findings"]
        ai = await recommend(
            settings,
            category=document["category"],
            document_type=document["document_type"],
            text=masked,
            fields=fields,
            findings=findings if isinstance(findings, list) else [],
        )
        if not await _set_status(
            database,
            document["public_id"],
            "READY",
            {"ai": ai, "failure_reason": ""},
        ):
            return
    except Exception as exc:
        still_there = await database.documents.find_one({"public_id": document["public_id"]})
        if still_there is None:
            return
        logger.exception("Document %s failed processing", document["public_id"])
        reason = str(exc).splitlines()[0][:180] if isinstance(exc, RuntimeError) else type(exc).__name__
        await _set_status(
            database,
            document["public_id"],
            "FAILED",
            {"failure_reason": reason},
        )
        raise
    finally:
        await _refresh_application(database, document["application_id"])


async def _set_status(database: Any, public_id: str, status: str, extra: dict[str, Any]) -> bool:
    now = datetime.now(UTC)
    result = await database.documents.update_one(
        {"public_id": public_id},
        {
            "$set": {"status": status, "updated_at": now, **extra},
            "$push": {"events": {"status": status, "at": now}},
        },
    )
    # A removed document must not be written back into the collection.
    return result.matched_count > 0


async def _refresh_application(database: Any, application_id: str) -> None:
    application = await database.applications.find_one({"public_id": application_id})
    if application is None or application["status"] in {"APPROVED", "REJECTED"}:
        return
    cursor = database.documents.find({"application_id": application_id})
    documents = await cursor.to_list(length=100)
    statuses = [item["status"] for item in documents]
    submitted = application.get("submitted_at") is not None or any(
        item["status"] in {"VERIFIED", "REJECTED"} for item in documents
    )
    if any(status in IN_PROGRESS for status in statuses):
        status = "PROCESSING"
    elif submitted and statuses:
        status = "UNDER_REVIEW"
    else:
        status = "SUBMITTED"
    await database.applications.update_one(
        {"public_id": application_id},
        {"$set": {"status": status, "updated_at": datetime.now(UTC)}},
    )


def open_client(settings: Settings) -> AsyncMongoClient:
    return AsyncMongoClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
        tz_aware=True,
    )
