export interface AccountProfile {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
}

export interface AccountSession {
  access_token: string;
  user: AccountProfile;
}

export interface ApplicantHome {
  user: AccountProfile;
  application: ApplicationDetail | null;
}

export interface ApplicationSummary {
  id: string;
  status: string;
  submitted: boolean;
  first_name: string;
  last_name: string;
  email: string | null;
  phone: string | null;
  decision_comment: string;
  examiner_email: string;
  decided_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Finding {
  code: string;
  severity: string;
  message: string;
}

export interface DocumentRecord {
  id: string;
  application_id: string;
  category: string;
  document_type: string;
  content_type: string;
  size_bytes: number;
  original_filename: string;
  status: string;
  failure_reason: string;
  examiner_comment: string;
  examiner_email: string;
  created_at: string;
  updated_at: string;
  ocr_text?: string;
  extracted_fields?: Record<string, string>;
  validation?: { readable: boolean; findings: Finding[] } | null;
  ai?: { status: string; summary: string; concerns: string[] } | null;
  events?: { status: string; at: string | null }[];
}

export interface AuditRecord {
  action: string;
  actor_email: string;
  comment: string;
  document_id: string;
  created_at: string | null;
}

export interface ApplicationDetail extends ApplicationSummary {
  documents: DocumentRecord[];
  audits?: AuditRecord[];
}

export interface PageResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
