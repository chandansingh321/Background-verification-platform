"""Application status follows document progress. Examiner decisions are never overwritten."""

IN_PROGRESS_DOCUMENT_STATUSES = frozenset(
    {"UPLOADED", "QUEUED", "PROCESSING", "OCR_COMPLETED", "VALIDATION_COMPLETED"}
)
FINAL_APPLICATION_STATUSES = frozenset({"APPROVED", "REJECTED"})
EXAMINER_DOCUMENT_STATUSES = frozenset({"VERIFIED", "REJECTED"})


def next_application_status(current: str, document_statuses: list[str], *, submitted: bool) -> str:
    if current in FINAL_APPLICATION_STATUSES:
        return current
    if not document_statuses:
        return "SUBMITTED"
    if any(status in IN_PROGRESS_DOCUMENT_STATUSES for status in document_statuses):
        return "PROCESSING"
    # Processing can finish before the applicant chooses to send the file.
    if submitted:
        return "UNDER_REVIEW"
    return "SUBMITTED"
