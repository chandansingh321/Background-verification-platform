import { http } from "@/services/http";
import type {
  AccountSession,
  ApplicantHome,
  ApplicationDetail,
  ApplicationSummary,
  DocumentRecord,
  PageResult,
} from "@/types/records";

export async function registerAccount(values: {
  first_name: string;
  last_name: string;
  email: string;
  country_code: string;
  phone: string;
  password: string;
}): Promise<AccountSession> {
  const response = await http.post("/api/v1/auth/register", values);
  return response.data;
}

export async function loginAccount(email: string, password: string): Promise<AccountSession> {
  const response = await http.post("/api/v1/auth/login", { email, password });
  return response.data;
}

export async function fetchHome(): Promise<ApplicantHome> {
  const response = await http.get("/api/v1/applicant/home");
  return response.data;
}

export async function submitApplication(): Promise<ApplicationDetail> {
  const response = await http.post("/api/v1/applications/submit");
  return response.data;
}

export async function createApplication(): Promise<{ application: ApplicationSummary }> {
  const response = await http.post("/api/v1/applications", {});
  return response.data;
}

export async function removeDocument(documentId: string): Promise<void> {
  await http.delete(`/api/v1/applications/documents/${documentId}`);
}

export async function uploadDocument(category: string, documentType: string, file: File): Promise<DocumentRecord> {
  const body = new FormData();
  body.append("category", category);
  body.append("document_type", documentType);
  body.append("file", file);
  const response = await http.post("/api/v1/applications/documents", body);
  return response.data;
}

export async function requestOtp(phone: string): Promise<{ message: string; dev_otp?: string }> {
  const response = await http.post("/api/v1/otp/request", { phone });
  return response.data;
}

export async function verifyOtp(phone: string, code: string): Promise<{ access_token: string }> {
  const response = await http.post("/api/v1/otp/verify", { phone, code });
  return response.data;
}

export async function fetchOwnApplication(): Promise<ApplicationDetail> {
  const response = await http.get("/api/v1/applicant/application");
  return response.data;
}

export async function loginAdmin(email: string, password: string): Promise<{ access_token: string; name: string }> {
  const response = await http.post("/api/v1/admin/login", { email, password });
  return response.data;
}

export async function fetchSummary(): Promise<{
  applications: Record<string, number>;
  documents: Record<string, number>;
}> {
  const response = await http.get("/api/v1/admin/summary");
  return response.data;
}

export async function fetchApplications(params: {
  q: string;
  status: string;
  document_status: string;
  page: number;
}): Promise<PageResult<ApplicationSummary>> {
  const response = await http.get("/api/v1/admin/applications", { params });
  return response.data;
}

export async function fetchApplication(id: string): Promise<ApplicationDetail> {
  const response = await http.get(`/api/v1/admin/applications/${id}`);
  return response.data;
}

export async function decideDocument(
  id: string,
  decision: "approve" | "reject",
  comment: string,
): Promise<DocumentRecord> {
  const response = await http.post(`/api/v1/admin/documents/${id}/decision`, { decision, comment });
  return response.data;
}

export async function decideApplication(
  id: string,
  decision: "approve" | "reject",
  comment: string,
): Promise<ApplicationSummary> {
  const response = await http.post(`/api/v1/admin/applications/${id}/decision`, { decision, comment });
  return response.data;
}

export async function fetchPreviewUrl(id: string): Promise<string> {
  const response = await http.get(`/api/v1/admin/documents/${id}/preview`);
  return response.data.url as string;
}
