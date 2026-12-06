import subprocess
import sys
import time
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.main import app

WORKER_ROOT = Path(__file__).resolve().parents[2] / "worker"


def _pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Government of India\nAadhaar\nName: Asha Verma\nDOB: 12/03/1994\n1234 5678 9012\n"
        "This identity document is issued for verification.",
    )
    return document.tobytes()


def _process(document_id: str) -> None:
    script = (
        "import asyncio\n"
        "from app.config import get_settings\n"
        "from app.pipeline import open_client, process_payload\n"
        "async def main():\n"
        "    settings = get_settings()\n"
        "    client = open_client(settings)\n"
        "    await process_payload(client[settings.mongodb_db_name], {'document_id': '%s'})\n"
        "    await client.close()\n"
        "asyncio.run(main())\n" % document_id
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=WORKER_ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr


def test_application_moves_from_upload_to_examiner_decision() -> None:
    phone = f"9{int(time.time() * 1000) % 1_000_000_000:09d}"
    with TestClient(app) as client:
        ready = client.get("/api/v1/health")
        if ready.status_code != 200:
            pytest.skip("MongoDB is not reachable")

        email = f"asha.{phone}@example.com"
        password = "Applicant123"
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "first_name": "Asha",
                "last_name": "Verma",
                "email": email,
                "country_code": "+91",
                "phone": phone,
                "password": password,
            },
        )
        assert registered.status_code == 201, registered.text
        applicant = {"Authorization": f"Bearer {registered.json()['access_token']}"}

        created = client.post("/api/v1/applications", headers=applicant)
        assert created.status_code == 201, created.text
        application_id = created.json()["application"]["id"]

        uploaded = client.post(
            "/api/v1/applications/documents",
            headers=applicant,
            data={"category": "identity", "document_type": "aadhaar_card"},
            files={"file": ("aadhaar.pdf", _pdf(), "application/pdf")},
        )
        assert uploaded.status_code == 201, uploaded.text
        removed = client.delete(
            f"/api/v1/applications/documents/{uploaded.json()['id']}",
            headers=applicant,
        )
        assert removed.status_code == 204, removed.text
        replaced = client.post(
            "/api/v1/applications/documents",
            headers=applicant,
            data={"category": "identity", "document_type": "aadhaar_card"},
            files={"file": ("aadhaar.pdf", _pdf(), "application/pdf")},
        )
        assert replaced.status_code == 201, replaced.text
        document_id = replaced.json()["id"]
        assert replaced.json()["status"] in {"UPLOADED", "QUEUED"}
        home = client.get("/api/v1/applicant/home", headers=applicant)
        assert [item["id"] for item in home.json()["application"]["documents"]] == [document_id]

        _process(document_id)

        login = client.post(
            "/api/v1/admin/login",
            json={"email": "admin@example.com", "password": "ChangeMe123!"},
        )
        assert login.status_code == 200, login.text
        admin = {"Authorization": f"Bearer {login.json()['access_token']}"}
        summary = client.get("/api/v1/admin/summary", headers=admin)
        assert summary.status_code == 200, summary.text
        assert summary.json()["applications"]

        waiting = client.get(f"/api/v1/admin/applications/{application_id}", headers=admin)
        assert waiting.status_code == 200, waiting.text
        assert waiting.json()["submitted"] is False
        assert waiting.json()["documents"][0]["status"] == "READY"
        blocked = client.post(
            f"/api/v1/admin/documents/{document_id}/decision",
            headers=admin,
            json={"decision": "approve", "comment": "Too early."},
        )
        assert blocked.status_code == 409, blocked.text

        submitted = client.post("/api/v1/applications/submit", headers=applicant)
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["status"] == "UNDER_REVIEW"
        assert submitted.json()["documents"][0]["status"] == "NEEDS_REVIEW"

        detail = client.get(f"/api/v1/admin/applications/{application_id}", headers=admin)
        assert detail.status_code == 200, detail.text
        document = detail.json()["documents"][0]
        assert document["status"] == "NEEDS_REVIEW"
        assert document["extracted_fields"]["name"] == "Asha Verma"
        assert "5678" not in document["ocr_text"]

        preview = client.get(f"/api/v1/admin/documents/{document_id}/preview", headers=admin)
        assert preview.status_code == 200
        file_response = client.get(preview.json()["url"].removeprefix("http://127.0.0.1:8000"))
        assert file_response.status_code == 200
        assert file_response.content.startswith(b"%PDF")

        verified = client.post(
            f"/api/v1/admin/documents/{document_id}/decision",
            headers=admin,
            json={"decision": "approve", "comment": "Name matches."},
        )
        assert verified.status_code == 200, verified.text
        assert verified.json()["status"] == "VERIFIED"

        approved = client.post(
            f"/api/v1/admin/applications/{application_id}/decision",
            headers=admin,
            json={"decision": "approve", "comment": "All documents verified."},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "APPROVED"
        blocked = client.delete(f"/api/v1/applications/documents/{document_id}", headers=applicant)
        assert blocked.status_code == 409, blocked.text

        signed_in = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert signed_in.status_code == 200, signed_in.text
        own = client.get(
            "/api/v1/applicant/application",
            headers={"Authorization": f"Bearer {signed_in.json()['access_token']}"},
        )
        assert own.status_code == 200
        assert own.json()["status"] == "APPROVED"
        assert "ocr_text" not in own.json()["documents"][0]
