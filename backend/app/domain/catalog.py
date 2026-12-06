"""Document categories stay separate from the type chosen inside each category."""

IDENTITY = "identity"
ADDRESS = "address"
EDUCATION = "education"

CATEGORIES = (IDENTITY, ADDRESS, EDUCATION)

# Identity and address are one document each. Education can be repeated.
SINGLE_DOCUMENT_CATEGORIES = frozenset({IDENTITY, ADDRESS})

DOCUMENT_TYPES: dict[str, tuple[str, ...]] = {
    IDENTITY: (
        "aadhaar_card",
        "pan_card",
        "passport",
        "voter_id",
        "driving_licence",
        "other",
    ),
    ADDRESS: (
        "aadhaar_card",
        "passport",
        "voter_id",
        "driving_licence",
        "other",
    ),
    EDUCATION: (
        "tenth",
        "twelfth",
        "diploma",
        "graduation",
        "post_graduation",
        "phd",
        "other",
    ),
}

TYPE_LABELS: dict[str, str] = {
    "aadhaar_card": "Aadhaar Card",
    "pan_card": "PAN Card",
    "passport": "Passport",
    "voter_id": "Voter ID",
    "driving_licence": "Driving Licence",
    "tenth": "10th Certificate",
    "twelfth": "12th Certificate",
    "diploma": "Diploma",
    "graduation": "Graduation",
    "post_graduation": "Post Graduation",
    "phd": "PhD",
    "other": "Other",
}


def type_allowed(category: str, document_type: str) -> bool:
    return document_type in DOCUMENT_TYPES.get(category, ())
