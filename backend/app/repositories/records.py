import re
from datetime import timedelta
from typing import Any

from app.domain.phone import phone_digits
from app.repositories.common import new_id, utcnow, without_id


class Records:
    """MongoDB access for the verification collections."""

    def __init__(self, database: Any) -> None:
        self.database = database

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        return await self.database.users.find_one({"email": email.lower()})

    async def find_user_by_phone(self, phone: str) -> dict[str, Any] | None:
        return await self.database.users.find_one({"phone": phone})

    async def find_user_by_public_id(self, public_id: str) -> dict[str, Any] | None:
        return await self.database.users.find_one({"public_id": public_id})

    async def insert_applicant(self, fields: dict[str, Any]) -> dict[str, Any]:
        document = {
            "public_id": new_id(),
            "role": "applicant",
            "created_at": utcnow(),
            **fields,
        }
        await self.database.users.insert_one(document)
        return document

    async def create_application(self, fields: dict[str, Any]) -> dict[str, Any]:
        now = utcnow()
        document = {
            "public_id": new_id(),
            "status": "SUBMITTED",
            "submitted_at": None,
            "decision_comment": "",
            "examiner_email": "",
            "decided_at": None,
            "created_at": now,
            "updated_at": now,
            **fields,
        }
        await self.database.applications.insert_one(document)
        return document

    async def find_application(self, public_id: str) -> dict[str, Any] | None:
        return await self.database.applications.find_one({"public_id": public_id})

    async def find_application_by_applicant(self, applicant_id: str) -> dict[str, Any] | None:
        cursor = self.database.applications.find({"applicant_id": applicant_id}).sort("created_at", -1).limit(1)
        items = await cursor.to_list(length=1)
        return items[0] if items else None

    async def find_application_by_phone(self, phone: str) -> dict[str, Any] | None:
        cursor = self.database.applications.find({"phone": phone}).sort("created_at", -1).limit(1)
        items = await cursor.to_list(length=1)
        return items[0] if items else None

    async def save_application(self, public_id: str, changes: dict[str, Any]) -> None:
        changes["updated_at"] = utcnow()
        await self.database.applications.update_one({"public_id": public_id}, {"$set": changes})

    async def list_applications(
        self,
        *,
        query: str,
        status: str | None,
        document_status: str | None,
        skip: int,
        limit: int,
    ) -> tuple[list[dict[str, Any]], int]:
        filters: dict[str, Any] = {}
        if status:
            filters["status"] = status
        if query:
            escaped = re.escape(query)
            clauses: list[dict[str, Any]] = [
                {"first_name": {"$regex": escaped, "$options": "i"}},
                {"last_name": {"$regex": escaped, "$options": "i"}},
                {"email": {"$regex": escaped, "$options": "i"}},
            ]
            digits = phone_digits(query)
            if len(digits) >= 4:
                clauses.append({"phone": {"$regex": re.escape(digits)}})
            filters["$or"] = clauses
        if document_status:
            application_ids = await self.database.documents.distinct(
                "application_id",
                {"status": document_status},
            )
            filters["public_id"] = {"$in": application_ids}
        total = await self.database.applications.count_documents(filters)
        cursor = (
            self.database.applications.find(filters).sort("created_at", -1).skip(skip).limit(limit)
        )
        return await cursor.to_list(length=limit), total

    async def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
        cursor = await self.database.applications.aggregate(pipeline)
        async for row in cursor:
            counts[str(row["_id"])] = int(row["count"])
        return counts

    async def document_status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
        cursor = await self.database.documents.aggregate(pipeline)
        async for row in cursor:
            counts[str(row["_id"])] = int(row["count"])
        return counts

    async def insert_document(self, document: dict[str, Any]) -> dict[str, Any]:
        now = utcnow()
        stored = {
            "public_id": new_id(),
            "status": "UPLOADED",
            "ocr_text": "",
            "extracted_fields": {},
            "validation": None,
            "ai": None,
            "examiner_comment": "",
            "examiner_email": "",
            "failure_reason": "",
            "processing_attempts": 0,
            "events": [{"status": "UPLOADED", "at": now}],
            "created_at": now,
            "updated_at": now,
            **document,
        }
        await self.database.documents.insert_one(stored)
        return stored

    async def find_document(self, public_id: str) -> dict[str, Any] | None:
        return await self.database.documents.find_one({"public_id": public_id})

    async def list_documents(self, application_id: str) -> list[dict[str, Any]]:
        cursor = self.database.documents.find({"application_id": application_id}).sort("created_at", 1)
        return await cursor.to_list(length=100)

    async def delete_document(self, public_id: str) -> None:
        await self.database.documents.delete_one({"public_id": public_id})

    async def cancel_outbox_for_document(self, document_id: str) -> None:
        # A published job can still be in the queue. Cancelled tells the worker to stop.
        await self.database.outbox.update_many(
            {
                "payload.document_id": document_id,
                "status": {"$in": ["pending", "published", "processing"]},
            },
            {"$set": {"status": "cancelled", "updated_at": utcnow()}},
        )

    async def set_document_status(
        self,
        public_id: str,
        status: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        now = utcnow()
        changes: dict[str, Any] = {"status": status, "updated_at": now}
        if extra:
            changes.update(extra)
        await self.database.documents.update_one(
            {"public_id": public_id},
            {"$set": changes, "$push": {"events": {"status": status, "at": now}}},
        )

    async def insert_outbox(self, public_id: str, payload: dict[str, Any]) -> None:
        now = utcnow()
        await self.database.outbox.insert_one(
            {
                "public_id": public_id,
                "status": "pending",
                "attempts": 0,
                "payload": payload,
                "created_at": now,
                "updated_at": now,
            }
        )

    async def mark_outbox(self, public_id: str, status: str) -> None:
        await self.database.outbox.update_one(
            {"public_id": public_id},
            {"$set": {"status": status, "updated_at": utcnow()}},
        )

    async def pending_outbox(self, limit: int = 10) -> list[dict[str, Any]]:
        cursor = self.database.outbox.find({"status": "pending"}).sort("created_at", 1).limit(limit)
        return await cursor.to_list(length=limit)

    async def claim_outbox(self, public_id: str) -> dict[str, Any] | None:
        return await self.database.outbox.find_one_and_update(
            {"public_id": public_id, "status": "pending"},
            {"$set": {"status": "processing", "updated_at": utcnow()}, "$inc": {"attempts": 1}},
        )

    async def record_limit_hit(self, phone: str, kind: str) -> None:
        await self.database.otp_limits.insert_one(
            {"phone": phone, "kind": kind, "created_at": utcnow()}
        )

    async def count_limit_hits(self, phone: str, kind: str, window: timedelta) -> int:
        since = utcnow() - window
        return await self.database.otp_limits.count_documents(
            {"phone": phone, "kind": kind, "created_at": {"$gte": since}}
        )

    async def replace_otp(self, challenge: dict[str, Any]) -> None:
        await self.database.otp_challenges.delete_many({"phone": challenge["phone"]})
        await self.database.otp_challenges.insert_one(challenge)

    async def find_otp(self, phone: str) -> dict[str, Any] | None:
        return await self.database.otp_challenges.find_one({"phone": phone})

    async def increment_otp_attempts(self, phone: str) -> None:
        await self.database.otp_challenges.update_one({"phone": phone}, {"$inc": {"attempts": 1}})

    async def delete_otp(self, phone: str) -> None:
        await self.database.otp_challenges.delete_many({"phone": phone})

    async def add_audit(self, entry: dict[str, Any]) -> None:
        entry["created_at"] = utcnow()
        await self.database.audits.insert_one(entry)

    async def list_audits(self, application_id: str) -> list[dict[str, Any]]:
        cursor = self.database.audits.find({"application_id": application_id}).sort("created_at", 1)
        return await cursor.to_list(length=200)


def dump(document: dict[str, Any] | None) -> dict[str, Any] | None:
    if document is None:
        return None
    return without_id(document)
