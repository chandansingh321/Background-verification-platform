import { apiGet } from "@/services/apiClient";
import { isHealthReport, type HealthReport } from "@/types/health";

export async function fetchHealth(): Promise<HealthReport> {
  // 503 still carries a health report when MongoDB is down.
  const body = await apiGet("/api/v1/health", { acceptStatuses: [200, 503] });
  if (!isHealthReport(body)) {
    throw new Error("The API returned an unexpected health response.");
  }
  return body;
}
