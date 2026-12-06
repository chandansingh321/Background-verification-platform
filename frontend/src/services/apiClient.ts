const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status: number, code: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function apiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (typeof configured === "string" && configured.trim() !== "") {
    return configured.replace(/\/$/, "");
  }
  return DEFAULT_API_BASE_URL;
}

function messageFromBody(body: unknown): string {
  if (typeof body !== "object" || body === null || !("error" in body)) {
    return "The request failed.";
  }
  const error = body.error;
  if (typeof error !== "object" || error === null || !("message" in error)) {
    return "The request failed.";
  }
  return typeof error.message === "string" ? error.message : "The request failed.";
}

function codeFromBody(body: unknown): string {
  if (typeof body !== "object" || body === null || !("error" in body)) {
    return "request_error";
  }
  const error = body.error;
  if (typeof error !== "object" || error === null || !("code" in error)) {
    return "request_error";
  }
  return typeof error.code === "string" ? error.code : "request_error";
}

interface ApiGetOptions {
  acceptStatuses?: number[];
}

/**
 * One outbound GET helper so later phases can add auth headers here
 * instead of inside each screen.
 */
export async function apiGet(path: string, options: ApiGetOptions = {}): Promise<unknown> {
  const acceptStatuses = options.acceptStatuses ?? [200];
  let response: Response;

  try {
    response = await fetch(`${apiBaseUrl()}${path}`, {
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new ApiError("The API could not be reached.", 0, "network_error");
  }

  const body: unknown = await response.json().catch(() => null);
  if (!acceptStatuses.includes(response.status)) {
    throw new ApiError(messageFromBody(body), response.status, codeFromBody(body));
  }
  return body;
}
