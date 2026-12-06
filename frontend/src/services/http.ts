import axios, { type AxiosError } from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export const http = axios.create({
  baseURL,
  headers: { Accept: "application/json" },
});

http.interceptors.request.use((config) => {
  if (config.headers.Authorization) {
    return config;
  }
  const url = config.url ?? "";
  const token = url.includes("/admin")
    ? localStorage.getItem("adminToken")
    : localStorage.getItem("applicantToken");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

interface ErrorBody {
  error?: {
    message?: string;
  };
}

export function isUnauthorized(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === 401;
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const body = (error as AxiosError<ErrorBody>).response?.data;
    if (body?.error?.message) {
      return body.error.message;
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong.";
}
