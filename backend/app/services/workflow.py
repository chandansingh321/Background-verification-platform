import re
from datetime import timedelta
from typing import Any

from fastapi import UploadFile
from pymongo.errors import DuplicateKeyError

from app.config.settings import get_settings
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.core.security import (
    create_token,
    decode_token,
    hash_otp,
    hash_password,
    new_otp_code,
    otp_matches,
    verify_password,
)
from app.domain.catalog import SINGLE_DOCUMENT_CATEGORIES, type_allowed
from app.domain.files import detect_content_type, display_filename, extension_for
from app.domain.phone import assemble_phone, format_phone, mask_phone, normalize_phone
from app.domain.status import EXAMINER_DOCUMENT_STATUSES, IN_PROGRESS_DOCUMENT_STATUSES, next_application_status
from app.queues.publisher import publish_document_job
from app.repositories.common import new_id, utcnow
from app.repositories.records import Records
from app.services.presenters import application_view, audit_view, document_view
from app.storage.documents import get_storage, uses_s3

logger = get_logger(__name__)


def records() -> Records:
    from app.config.database import mongo

    return Records(mongo.database)


def _payload(token: str) -> dict[str, Any]:
    try:
        return decode_token(token)
    except ValueError as exc:
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized") from exc


def _user_view(user: dict[str, Any]) -> dict[str, str]:
    return {
        "id": user["public_id"],
        "first_name": user["first_name"],
        "last_name": user["last_name"],
        "email": user["email"],
        "phone": format_phone(user["phone"]),
    }


def _issue_applicant_token(user_id: str) -> str:
    settings = get_settings()
    return create_token(
        {"purpose": "applicant", "role": "applicant", "user_id": user_id},
        expires_in=timedelta(minutes=settings.access_token_minutes),
    )


async def register_applicant(body: dict[str, str]) -> dict[str, Any]:
    phone = assemble_phone(body.get("country_code") or "+91", body["phone"])
    if phone is None:
        phone = normalize_phone(body["phone"])
    if phone is None:
        raise AppError("Enter a valid mobile number for the selected country code.", status_code=422, code="validation_error")
    email = body["email"].lower()
    if email == get_settings().admin_email.lower():
        raise AppError("This email is already in use.", status_code=409, code="account_exists")
    store = records()
    if await store.find_user_by_email(email) is not None:
        raise AppError("This email is already in use.", status_code=409, code="account_exists")
    if await store.find_user_by_phone(phone) is not None:
        raise AppError("This phone number is already in use.", status_code=409, code="account_exists")
    try:
        created = await store.insert_applicant(
            {
                "first_name": body["first_name"],
                "last_name": body["last_name"],
                "email": email,
                "phone": phone,
                "password_hash": hash_password(body["password"]),
            }
        )
    except DuplicateKeyError as exc:
        raise AppError(
            "This email or phone number is already in use.",
            status_code=409,
            code="account_exists",
        ) from exc
    return {
        "access_token": _issue_applicant_token(created["public_id"]),
        "token_type": "bearer",
        "user": _user_view(created),
    }


async def login_applicant(email: str, password: str) -> dict[str, Any]:
    user = await records().find_user_by_email(email)
    if user is None or user.get("role") != "applicant" or not verify_password(password, user["password_hash"]):
        raise AppError("Email or password is incorrect.", status_code=401, code="unauthorized")
    return {
        "access_token": _issue_applicant_token(user["public_id"]),
        "token_type": "bearer",
        "user": _user_view(user),
    }


async def _require_applicant(token: str) -> dict[str, Any]:
    payload = _payload(token)
    if payload.get("purpose") != "applicant" or not payload.get("user_id"):
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    user = await records().find_user_by_public_id(str(payload["user_id"]))
    if user is None or user.get("role") != "applicant":
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    return user


async def create_application(token: str) -> dict[str, Any]:
    # Details come from the account so an application cannot disagree with registration.
    user = await _require_applicant(token)
    store = records()
    existing = await store.find_application_by_applicant(user["public_id"])
    if existing and existing["status"] not in {"APPROVED", "REJECTED"}:
        raise AppError(
            "You already have an open application.",
            status_code=409,
            code="application_exists",
        )
    created = await store.create_application(
        {
            "applicant_id": user["public_id"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "email": user["email"],
            "phone": user["phone"],
        }
    )
    return {"application": application_view(created, include_contact=True)}


async def _read_limited(upload: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise AppError("The file is larger than 10 MB.", status_code=413, code="file_too_large")
        chunks.append(chunk)
    if total == 0:
        raise AppError("Choose a file to upload.", status_code=422, code="validation_error")
    return b"".join(chunks)


async def add_document(
    upload_token: str,
    *,
    category: str,
    document_type: str,
    upload: UploadFile,
) -> dict[str, Any]:
    if not type_allowed(category, document_type):
        raise AppError("That document type does not belong to this category.", status_code=422, code="validation_error")
    store = records()
    application = await _application_for_upload(store, upload_token)
    application_id = application["public_id"]
    if application["status"] in {"APPROVED", "REJECTED"}:
        raise AppError("This application is already closed.", status_code=409, code="application_closed")
    existing = await store.list_documents(application_id)
    if category in SINGLE_DOCUMENT_CATEGORIES and any(item["category"] == category for item in existing):
        raise AppError("This category already has a document.", status_code=409, code="duplicate_document")
    settings = get_settings()
    data = await _read_limited(upload, settings.max_upload_bytes)
    content_type = detect_content_type(data)
    if content_type is None:
        raise AppError("Upload a PDF, JPG, or PNG file.", status_code=422, code="unsupported_file")
    document_id = new_id()
    outbox_id = new_id()
    storage_key = f"{application_id}/{document_id}{extension_for(content_type)}"
    payload = {
        "outbox_id": outbox_id,
        "application_id": application_id,
        "applicant_id": application["applicant_id"],
        "document_id": document_id,
        "storage_key": storage_key,
        "category": category,
        "document_type": document_type,
    }
    # The outbox row is written before the file so a crash cannot leave a file with no job.
    await store.insert_outbox(outbox_id, payload)
    await get_storage().save(storage_key, data, content_type)
    document = await store.insert_document(
        {
            "public_id": document_id,
            "application_id": application_id,
            "category": category,
            "document_type": document_type,
            "storage_key": storage_key,
            "content_type": content_type,
            "size_bytes": len(data),
            "original_filename": display_filename(upload.filename or "document"),
        }
    )
    if await publish_document_job(payload):
        await store.set_document_status(document_id, "QUEUED")
        await store.mark_outbox(outbox_id, "published")
        document["status"] = "QUEUED"
    await _refresh_application_status(store, application)
    return document_view(document, include_analysis=False)


async def remove_document(token: str, document_id: str) -> None:
    user = await _require_applicant(token)
    store = records()
    document = await store.find_document(document_id)
    application = None if document is None else await store.find_application(document["application_id"])
    if document is None or application is None or application.get("applicant_id") != user["public_id"]:
        raise AppError("Document not found.", status_code=404, code="not_found")
    if application["status"] in {"APPROVED", "REJECTED"}:
        raise AppError("This application is already closed.", status_code=409, code="application_closed")
    await store.cancel_outbox_for_document(document_id)
    await store.delete_document(document_id)
    try:
        await get_storage().delete(document["storage_key"])
    except AppError:
        raise
    except Exception:
        logger.warning("Stored file for document %s could not be deleted", document_id)
    await _refresh_application_status(store, application)
    logger.info("Applicant removed document %s", document_id)


async def relay_pending_jobs() -> None:
    store = records()
    pending = await store.pending_outbox()
    for row in pending:
        payload = row["payload"]
        document = await store.find_document(payload["document_id"])
        if document is None:
            continue
        if await publish_document_job(payload):
            await store.mark_outbox(row["public_id"], "published")
            if document["status"] == "UPLOADED":
                await store.set_document_status(document["public_id"], "QUEUED")


def _was_submitted(application: dict[str, Any], documents: list[dict[str, Any]]) -> bool:
    if application.get("submitted_at") is not None or application["status"] in {"APPROVED", "REJECTED"}:
        return True
    # An examiner decision means the file was already in review.
    return any(item["status"] in EXAMINER_DOCUMENT_STATUSES for item in documents)


async def _sync_application(store: Records, application: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep application status behind an explicit submit, and correct older auto-review rows."""
    documents = await store.list_documents(application["public_id"])
    submitted = _was_submitted(application, documents)
    if not submitted:
        for item in documents:
            if item["status"] == "NEEDS_REVIEW":
                await store.set_document_status(item["public_id"], "READY")
                item["status"] = "READY"
    status = next_application_status(
        application["status"],
        [item["status"] for item in documents],
        submitted=submitted,
    )
    if status != application["status"]:
        await store.save_application(application["public_id"], {"status": status})
        application["status"] = status
    return documents


async def _refresh_application_status(store: Records, application: dict[str, Any]) -> str:
    await _sync_application(store, application)
    return application["status"]


async def submit_application(token: str) -> dict[str, Any]:
    user = await _require_applicant(token)
    store = records()
    application = await store.find_application_by_applicant(user["public_id"])
    if application is None:
        raise AppError("Start an application before you submit.", status_code=404, code="not_found")
    if application["status"] in {"APPROVED", "REJECTED"}:
        raise AppError("This application is already closed.", status_code=409, code="application_closed")
    documents = await store.list_documents(application["public_id"])
    if _was_submitted(application, documents):
        raise AppError("This application is already submitted.", status_code=409, code="already_submitted")
    if not documents:
        raise AppError("Upload a document before you submit.", status_code=409, code="review_incomplete")
    if any(item["status"] in IN_PROGRESS_DOCUMENT_STATUSES for item in documents):
        raise AppError("Wait until each file finishes processing.", status_code=409, code="still_processing")
    if any(item["status"] == "FAILED" for item in documents):
        raise AppError("Remove files that could not be read before you submit.", status_code=409, code="processing_failed")
    submitted_at = utcnow()
    await store.save_application(application["public_id"], {"submitted_at": submitted_at, "status": "UNDER_REVIEW"})
    application["submitted_at"] = submitted_at
    application["status"] = "UNDER_REVIEW"
    for item in documents:
        if item["status"] == "READY":
            await store.set_document_status(item["public_id"], "NEEDS_REVIEW")
            item["status"] = "NEEDS_REVIEW"
    logger.info("Applicant submitted application %s", application["public_id"])
    return _application_bundle(application, documents)


async def request_otp(phone_input: str) -> dict[str, str]:
    message = "If an application exists for this phone, a verification code was created."
    phone = normalize_phone(phone_input)
    if phone is None:
        raise AppError("Enter a valid 10-digit mobile number.", status_code=422, code="validation_error")
    settings = get_settings()
    store = records()
    window = timedelta(minutes=settings.otp_request_window_minutes)
    attempts = await store.count_limit_hits(phone, "request", window)
    if attempts >= settings.otp_request_limit:
        raise AppError("Too many code requests. Try again later.", status_code=429, code="rate_limited")
    await store.record_limit_hit(phone, "request")
    application = await store.find_application_by_phone(phone)
    response = {"message": message}
    if application is None:
        return response
    code = new_otp_code()
    await store.replace_otp(
        {
            "phone": phone,
            "code_hash": hash_otp(code),
            "application_id": application["public_id"],
            "expires_at": utcnow() + timedelta(minutes=settings.otp_expire_minutes),
            "attempts": 0,
            "created_at": utcnow(),
        }
    )
    logger.info("OTP created for phone %s", mask_phone(phone))
    # No SMS provider is configured. Development can return the code so the flow is testable.
    if settings.debug and settings.environment.lower() != "production":
        response["dev_otp"] = code
    return response


async def verify_otp(phone_input: str, code: str) -> dict[str, Any]:
    phone = normalize_phone(phone_input)
    if phone is None or not re.fullmatch(r"\d{6}", code):
        raise AppError("The code is incorrect or has expired.", status_code=401, code="unauthorized")
    settings = get_settings()
    store = records()
    window = timedelta(minutes=settings.otp_request_window_minutes)
    if await store.count_limit_hits(phone, "verify", window) >= settings.otp_max_attempts * 2:
        raise AppError("Too many verification attempts. Try again later.", status_code=429, code="rate_limited")
    await store.record_limit_hit(phone, "verify")
    challenge = await store.find_otp(phone)
    invalid = AppError("The code is incorrect or has expired.", status_code=401, code="unauthorized")
    if challenge is None or challenge["expires_at"] < utcnow() or challenge["attempts"] >= settings.otp_max_attempts:
        raise invalid
    if not otp_matches(code, challenge["code_hash"]):
        await store.increment_otp_attempts(phone)
        raise invalid
    await store.delete_otp(phone)
    application = await store.find_application(challenge["application_id"])
    if application is None:
        raise invalid
    token = create_token(
        {
            "purpose": "applicant",
            "application_id": application["public_id"],
            "role": "applicant",
        },
        expires_in=timedelta(minutes=settings.access_token_minutes),
    )
    return {"access_token": token, "token_type": "bearer"}


async def _application_for_upload(store: Records, token: str) -> dict[str, Any]:
    payload = _payload(token)
    if payload.get("purpose") == "applicant" and payload.get("user_id"):
        application = await store.find_application_by_applicant(str(payload["user_id"]))
    elif payload.get("purpose") == "upload" and payload.get("application_id"):
        application = await store.find_application(str(payload["application_id"]))
    else:
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    if application is None:
        raise AppError("Start an application before uploading.", status_code=404, code="not_found")
    return application


def _application_bundle(application: dict[str, Any], documents: list[dict[str, Any]]) -> dict[str, Any]:
    view = application_view(application, include_contact=True)
    view["documents"] = [document_view(item, include_analysis=False) for item in documents]
    return view


async def applicant_home(token: str) -> dict[str, Any]:
    user = await _require_applicant(token)
    store = records()
    application = await store.find_application_by_applicant(user["public_id"])
    bundled = None
    if application is not None:
        documents = await _sync_application(store, application)
        bundled = _application_bundle(application, documents)
    return {"user": _user_view(user), "application": bundled}


async def applicant_application(token: str) -> dict[str, Any]:
    payload = _payload(token)
    store = records()
    if payload.get("purpose") == "applicant" and payload.get("user_id"):
        application = await store.find_application_by_applicant(str(payload["user_id"]))
    elif payload.get("purpose") == "applicant" and payload.get("application_id"):
        application = await store.find_application(str(payload["application_id"]))
    else:
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    if application is None:
        raise AppError("You have not started an application.", status_code=404, code="not_found")
    documents = await _sync_application(store, application)
    return _application_bundle(application, documents)


async def login_admin(email: str, password: str) -> dict[str, str]:
    user = await records().find_user_by_email(email)
    if user is None or user.get("role") != "admin" or not verify_password(password, user["password_hash"]):
        raise AppError("Email or password is incorrect.", status_code=401, code="unauthorized")
    settings = get_settings()
    token = create_token(
        {"purpose": "access", "role": "admin", "email": user["email"]},
        expires_in=timedelta(minutes=settings.access_token_minutes),
    )
    return {"access_token": token, "token_type": "bearer", "email": user["email"], "name": user["name"]}


def require_admin(token: str) -> str:
    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized") from exc
    if payload.get("purpose") != "access" or payload.get("role") != "admin" or not payload.get("email"):
        raise AppError("Sign in again to continue.", status_code=401, code="unauthorized")
    return str(payload["email"])


async def admin_summary() -> dict[str, Any]:
    store = records()
    return {
        "applications": await store.status_counts(),
        "documents": await store.document_status_counts(),
    }


async def admin_applications(
    *,
    query: str,
    status: str | None,
    document_status: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    store = records()
    items, total = await store.list_applications(
        query=query.strip(),
        status=status,
        document_status=document_status,
        skip=(page - 1) * page_size,
        limit=page_size,
    )
    views = []
    for item in items:
        await _sync_application(store, item)
        views.append(application_view(item, include_contact=True))
    return {
        "items": views,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def admin_application_detail(application_id: str) -> dict[str, Any]:
    store = records()
    application = await store.find_application(application_id)
    if application is None:
        raise AppError("Application not found.", status_code=404, code="not_found")
    documents = await _sync_application(store, application)
    audits = await store.list_audits(application_id)
    view = application_view(application, include_contact=True)
    view["documents"] = [document_view(item, include_analysis=True) for item in documents]
    view["audits"] = [audit_view(item) for item in audits]
    return view


async def preview_link(document_id: str) -> dict[str, str]:
    document = await records().find_document(document_id)
    if document is None:
        raise AppError("Document not found.", status_code=404, code="not_found")
    settings = get_settings()
    if uses_s3(settings):
        storage = get_storage()
        url = await storage.presign(document["storage_key"])  # type: ignore[attr-defined]
        return {"url": url}
    token = create_token(
        {"purpose": "preview", "document_id": document_id},
        expires_in=timedelta(minutes=settings.preview_token_minutes),
    )
    return {"url": f"{settings.public_api_base_url}{settings.api_v1_prefix}/files/{token}"}


async def read_preview(token: str) -> tuple[bytes, str]:
    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise AppError("This preview link has expired.", status_code=401, code="unauthorized") from exc
    if payload.get("purpose") != "preview" or not payload.get("document_id"):
        raise AppError("This preview link has expired.", status_code=401, code="unauthorized")
    document = await records().find_document(str(payload["document_id"]))
    if document is None:
        raise AppError("Document not found.", status_code=404, code="not_found")
    storage = get_storage()
    if uses_s3():
        raise AppError("Use the short-lived S3 link for this document.", status_code=400, code="use_presigned_url")
    data = await storage.read(document["storage_key"])
    return data, document["content_type"]


async def decide_document(
    examiner_email: str,
    document_id: str,
    *,
    decision: str,
    comment: str,
) -> dict[str, Any]:
    if decision not in {"approve", "reject"}:
        raise AppError("Choose approve or reject.", status_code=422, code="validation_error")
    if decision == "reject" and not comment.strip():
        raise AppError("A rejection reason is required.", status_code=422, code="validation_error")
    store = records()
    document = await store.find_document(document_id)
    if document is None:
        raise AppError("Document not found.", status_code=404, code="not_found")
    application = await store.find_application(document["application_id"])
    if application is None or not _was_submitted(application, [document]):
        raise AppError("The applicant has not submitted this application.", status_code=409, code="not_submitted")
    if document["status"] in IN_PROGRESS_DOCUMENT_STATUSES:
        raise AppError("This document is still processing.", status_code=409, code="still_processing")
    if decision == "approve" and document["status"] not in {"NEEDS_REVIEW", "VERIFIED", "REJECTED"}:
        raise AppError(
            "A failed or unfinished document cannot be verified.",
            status_code=409,
            code="processing_failed",
        )
    status = "VERIFIED" if decision == "approve" else "REJECTED"
    await store.set_document_status(
        document_id,
        status,
        {"examiner_comment": comment.strip(), "examiner_email": examiner_email},
    )
    await store.add_audit(
        {
            "application_id": document["application_id"],
            "document_id": document_id,
            "actor_email": examiner_email,
            "action": "document_verified" if status == "VERIFIED" else "document_rejected",
            "comment": comment.strip(),
        }
    )
    application = await store.find_application(document["application_id"])
    if application is not None:
        await _refresh_application_status(store, application)
    updated = await store.find_document(document_id)
    assert updated is not None
    return document_view(updated, include_analysis=True)


async def decide_application(
    examiner_email: str,
    application_id: str,
    *,
    decision: str,
    comment: str,
) -> dict[str, Any]:
    if decision not in {"approve", "reject"}:
        raise AppError("Choose approve or reject.", status_code=422, code="validation_error")
    if decision == "reject" and not comment.strip():
        raise AppError("A rejection reason is required.", status_code=422, code="validation_error")
    store = records()
    application = await store.find_application(application_id)
    if application is None:
        raise AppError("Application not found.", status_code=404, code="not_found")
    documents = await store.list_documents(application_id)
    if not _was_submitted(application, documents):
        raise AppError("The applicant has not submitted this application.", status_code=409, code="not_submitted")
    if not documents:
        raise AppError("Upload the required documents before a final decision.", status_code=409, code="review_incomplete")
    if any(item["status"] not in EXAMINER_DOCUMENT_STATUSES for item in documents):
        raise AppError("Review every document before the final decision.", status_code=409, code="review_incomplete")
    if decision == "approve" and any(item["status"] != "VERIFIED" for item in documents):
        raise AppError(
            "Approve the application only when every document is verified.",
            status_code=409,
            code="documents_not_verified",
        )
    status = "APPROVED" if decision == "approve" else "REJECTED"
    await store.save_application(
        application_id,
        {
            "status": status,
            "decision_comment": comment.strip(),
            "examiner_email": examiner_email,
            "decided_at": utcnow(),
        },
    )
    await store.add_audit(
        {
            "application_id": application_id,
            "document_id": "",
            "actor_email": examiner_email,
            "action": "application_approved" if status == "APPROVED" else "application_rejected",
            "comment": comment.strip(),
        }
    )
    updated = await store.find_application(application_id)
    assert updated is not None
    return application_view(updated, include_contact=True)
