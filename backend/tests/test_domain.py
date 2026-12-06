from app.config.settings import Settings
from app.domain.files import detect_content_type
from app.domain.masking import mask_sensitive_text
from app.domain.phone import assemble_phone, format_phone, normalize_phone, phone_digits
from app.domain.status import next_application_status
from app.storage.documents import LocalStorage, uses_s3


def test_phone_accepts_indian_mobile_numbers() -> None:
    assert normalize_phone("9876543210") == "919876543210"
    assert normalize_phone("+91 98765-43210") == "919876543210"
    assert normalize_phone("12345") is None
    assert assemble_phone("+91", "9876543210") == "919876543210"
    assert assemble_phone("+44", "7911123456") == "447911123456"
    assert assemble_phone("+91", "12345") is None
    assert format_phone("919876543210") == "+91 9876543210"


def test_masking_hides_aadhaar_and_pan() -> None:
    masked = mask_sensitive_text("Aadhaar 1234 5678 9012 PAN ABCDE1234F")
    assert "1234 5678" not in masked
    assert "9012" in masked
    assert "ABCDE1234F" not in masked.upper() or "XXXXX1234X" in masked.upper()
    assert "XXXXX1234X" in masked.upper()


def test_file_signatures() -> None:
    assert detect_content_type(b"%PDF-1.7") == "application/pdf"
    assert detect_content_type(b"\xff\xd8\xff\x00") == "image/jpeg"
    assert detect_content_type(b"not a file") is None


def test_phone_search_keeps_digits_from_a_formatted_number() -> None:
    assert phone_digits("+91 98765 12399") == "919876512399"
    assert phone_digits("Asha") == ""


def test_storage_follows_environment() -> None:
    local = Settings(environment="local", aws_s3_bucket="bucket", aws_access_key_id="key", aws_secret_access_key="secret")
    development = Settings(environment="development")
    production = Settings(environment="production")
    forced_disk = Settings(environment="production", storage_backend="local")
    forced_s3 = Settings(environment="local", storage_backend="s3")
    assert uses_s3(local) is False
    assert uses_s3(development) is False
    assert uses_s3(production) is True
    assert uses_s3(forced_disk) is False
    assert uses_s3(forced_s3) is True


def test_local_storage_round_trip(tmp_path) -> None:  # noqa: ANN001
    storage = LocalStorage(tmp_path)
    import asyncio

    asyncio.run(storage.save("app/doc.pdf", b"%PDF", "application/pdf"))
    assert asyncio.run(storage.read("app/doc.pdf")) == b"%PDF"
    asyncio.run(storage.delete("app/doc.pdf"))
    assert not (tmp_path / "app" / "doc.pdf").exists()


def test_application_status_follows_documents() -> None:
    assert next_application_status("SUBMITTED", [], submitted=False) == "SUBMITTED"
    assert next_application_status("SUBMITTED", ["QUEUED"], submitted=False) == "PROCESSING"
    assert next_application_status("PROCESSING", ["READY"], submitted=False) == "SUBMITTED"
    assert next_application_status("PROCESSING", ["NEEDS_REVIEW", "FAILED"], submitted=True) == "UNDER_REVIEW"
    assert next_application_status("APPROVED", ["QUEUED"], submitted=True) == "APPROVED"
