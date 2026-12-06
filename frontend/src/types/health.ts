export type DependencyStatus = "ok" | "unavailable";

export interface HealthChecks {
  api: DependencyStatus;
  mongodb: DependencyStatus;
}

export interface HealthReport {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  checks: HealthChecks;
}

function isDependencyStatus(value: unknown): value is DependencyStatus {
  return value === "ok" || value === "unavailable";
}

export function isHealthReport(value: unknown): value is HealthReport {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const report = value as Record<string, unknown>;
  const checks = report.checks;
  if (typeof checks !== "object" || checks === null) {
    return false;
  }

  const checkRecord = checks as Record<string, unknown>;
  const statusOk = report.status === "ok" || report.status === "degraded";
  return (
    statusOk &&
    typeof report.service === "string" &&
    typeof report.environment === "string" &&
    isDependencyStatus(checkRecord.api) &&
    isDependencyStatus(checkRecord.mongodb)
  );
}
