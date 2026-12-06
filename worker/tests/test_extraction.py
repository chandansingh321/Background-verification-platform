from app.extraction import extract_fields
from app.validation import names_match, validate_document

SAMPLE = """
Government of India
Aadhaar
Name: Asha Verma
DOB: 12/03/1994
1234 5678 9012
"""


def test_extracts_masked_identity_fields() -> None:
    fields = extract_fields("identity", "aadhaar_card", SAMPLE)
    assert fields["name"] == "Asha Verma"
    assert fields["date_of_birth"] == "12/03/1994"
    assert fields["document_number"] == "XXXX-XXXX-9012"
    assert "expiry_date" not in fields
    assert "5678" not in fields["document_number"]


def test_name_match_and_type_warning() -> None:
    assert names_match("Asha Verma", "Asha Verma")
    assert not names_match("Asha Verma", "Ravi Kumar")
    result = validate_document(
        category="identity",
        document_type="passport",
        text=SAMPLE,
        fields=extract_fields("identity", "passport", SAMPLE),
        applicant_name="Asha Verma",
    )
    codes = [item["code"] for item in result["findings"]]
    assert "type_uncertain" in codes
    assert "name_mismatch" not in codes
