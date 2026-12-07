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


TENTH_MARKSHEET = """
BOARD OF SCHOOL EDUCATION UTTARAKHAND
HIGH SCHOOL EXAMINATION - 2018
(CERTIFICATE-CUM-MARKSHEET)
Roll No. 18111192
Certificate S.No. 11201039
This is to certify that
according to the Board's record
CHANDAN SINGH
Son/Daughter of Mrs. HANSI DEVI
and Mr. PUSHKAR SINGH
whose date of birth is (28-03-2003) TWENTY EIGHTH MARCH TWO THOUSAND THREE
has passed High School Examination held in March 2018 from School
GOVT INTER COLLEGE LOHALI NAINITAL
SUB CODE / NAME OF THE SUBJECT
001 HINDI 072
"""


def test_tenth_high_school_marksheet_extraction_and_validation() -> None:
    fields = extract_fields("education", "tenth", TENTH_MARKSHEET)
    assert fields["name"] == "CHANDAN SINGH"
    assert fields["date_of_birth"] == "28-03-2003"
    assert fields["passing_year"] == "2018"
    assert fields["institution_name"] == "BOARD OF SCHOOL EDUCATION UTTARAKHAND"
    assert fields["certificate_number"] == "11201039"
    assert fields["qualification"] == "tenth"

    result = validate_document(
        category="education",
        document_type="tenth",
        text=TENTH_MARKSHEET,
        fields=fields,
        applicant_name="Chandan Singh",
    )
    assert result["findings"] == []


AADHAAR_WITHOUT_NAME_LABEL = """
Unique Identification Authority of India
Government of India
CHANDAN SINGH
DOB: 28/03/2003
Male
1234 5678 2676
Address: S/O Pushkar Singh, Dhari, PO: Lohali, Nainital, Uttarakhand - 263135
"""


def test_aadhaar_without_explicit_name_label() -> None:
    fields = extract_fields("address", "aadhaar_card", AADHAAR_WITHOUT_NAME_LABEL)
    assert fields["name"] == "CHANDAN SINGH"
    assert fields["date_of_birth"] == "28/03/2003"
    assert fields["postal_code"] == "263135"
    assert fields["document_number"] == "XXXX-XXXX-2676"

    result = validate_document(
        category="address",
        document_type="aadhaar_card",
        text=AADHAAR_WITHOUT_NAME_LABEL,
        fields=fields,
        applicant_name="Chandan Singh",
    )
    assert result["findings"] == []
