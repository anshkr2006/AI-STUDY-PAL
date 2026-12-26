const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class ApiError extends Error {
  constructor(message, status, details = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export async function fetchCsrfToken() {
  const response = await fetch(`${API_BASE_URL}/api/auth/csrf-token`, {
    method: "GET",
    credentials: "include",
  });

  if (!response.ok) {
    throw new ApiError("Unable to initialize security token.", response.status);
  }

  const data = await response.json();
  return data.csrf_token;
}

export async function apiRequest(path, { method = "GET", body } = {}) {
  const headers = {};
  const upperMethod = method.toUpperCase();

  if (STATE_CHANGING_METHODS.has(upperMethod)) {
    const csrfToken = await fetchCsrfToken();
    headers["X-CSRFToken"] = csrfToken;
  }

  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isFormData) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: upperMethod,
    credentials: "include",
    headers,
    body: body !== undefined ? (isFormData ? body : JSON.stringify(body)) : undefined,
  });

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const message =
      data?.error || `Request failed with status ${response.status}.`;
    throw new ApiError(message, response.status, data?.details || null);
  }

  return data;
}
