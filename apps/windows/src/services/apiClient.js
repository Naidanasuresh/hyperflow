import { API_ROUTES } from "@hyperflow/shared-contracts";

const DEFAULT_API_BASE = "http://127.0.0.1:8787";

export class ApiClientError extends Error {
  constructor(message, { status = 0, code = "NETWORK_ERROR" } = {}) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

export function createApiClient({
  baseUrl = import.meta.env.VITE_DWANI_API_URL || DEFAULT_API_BASE,
  fetchImpl = globalThis.fetch,
} = {}) {
  const cleanBase = baseUrl.replace(/\/+$/, "");

  async function request(path, { method = "GET", token, body, signal } = {}) {
    const headers = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    if (body && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetchImpl(`${cleanBase}${path}`, {
      method,
      headers,
      body: body && !(body instanceof FormData) ? JSON.stringify(body) : body,
      signal,
    });

    if (!response.ok) {
      let code = "HTTP_ERROR";
      let message = `Request failed with status ${response.status}`;
      try {
        const errJson = await response.json();
        code = errJson?.detail?.code || errJson?.code || code;
        message = errJson?.detail?.message || errJson?.message || message;
      } catch {
        // Keep generic message
      }
      throw new ApiClientError(message, { status: response.status, code });
    }
    return response.json();
  }

  return {
    health: (signal) => request(API_ROUTES.health, { signal }),
    getLanguages: (signal) => request(API_ROUTES.languages, { signal }),
    getUsage: (token, signal) => request(API_ROUTES.usage, { token, signal }),
  };
}
