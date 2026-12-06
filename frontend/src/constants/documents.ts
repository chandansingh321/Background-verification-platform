export interface DocumentTypeOption {
  value: string;
  label: string;
}

export const IDENTITY_TYPES: DocumentTypeOption[] = [
  { value: "aadhaar_card", label: "Aadhaar Card" },
  { value: "pan_card", label: "PAN Card" },
  { value: "passport", label: "Passport" },
  { value: "voter_id", label: "Voter ID" },
  { value: "driving_licence", label: "Driving Licence" },
  { value: "other", label: "Other" },
];

export const ADDRESS_TYPES: DocumentTypeOption[] = [
  { value: "aadhaar_card", label: "Aadhaar Card" },
  { value: "passport", label: "Passport" },
  { value: "voter_id", label: "Voter ID" },
  { value: "driving_licence", label: "Driving Licence" },
  { value: "other", label: "Other" },
];

export const EDUCATION_TYPES: DocumentTypeOption[] = [
  { value: "tenth", label: "10th Certificate" },
  { value: "twelfth", label: "12th Certificate" },
  { value: "diploma", label: "Diploma" },
  { value: "graduation", label: "Graduation" },
  { value: "post_graduation", label: "Post Graduation" },
  { value: "phd", label: "PhD" },
  { value: "other", label: "Other" },
];

const TYPE_LABELS = new Map(
  [...IDENTITY_TYPES, ...ADDRESS_TYPES, ...EDUCATION_TYPES].map((item) => [item.value, item.label]),
);

export function documentTypeLabel(value: string): string {
  return TYPE_LABELS.get(value) ?? value.replaceAll("_", " ");
}

export const APPLICATION_STATUSES = ["SUBMITTED", "PROCESSING", "UNDER_REVIEW", "APPROVED", "REJECTED"];

const PROCESSING_DOCUMENT_STATUSES = new Set([
  "UPLOADED",
  "QUEUED",
  "PROCESSING",
  "OCR_COMPLETED",
  "VALIDATION_COMPLETED",
]);

export function visibleApplicationStatus(status: string, submitted: boolean): string {
  if (!submitted && status === "SUBMITTED") {
    return "NOT_SUBMITTED";
  }
  return status;
}

export function documentStillProcessing(status: string): boolean {
  return PROCESSING_DOCUMENT_STATUSES.has(status);
}

export const DOCUMENT_STATUSES = [
  "UPLOADED",
  "QUEUED",
  "PROCESSING",
  "OCR_COMPLETED",
  "VALIDATION_COMPLETED",
  "READY",
  "NEEDS_REVIEW",
  "VERIFIED",
  "REJECTED",
  "FAILED",
];
