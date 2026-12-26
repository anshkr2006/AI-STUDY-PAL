const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export class ApiError extends Error {
  constructor(message, status, details = null, { retryAfter = null, code = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
    this.retryAfter = retryAfter;
    this.code = code;
  }
}

function parseRetryAfterSeconds(headerValue, bodyRetryAfter) {
  if (typeof bodyRetryAfter === "number" && Number.isFinite(bodyRetryAfter) && bodyRetryAfter > 0) {
    return Math.ceil(bodyRetryAfter);
  }
  if (!headerValue) return null;
  const asNum = Number(headerValue);
  if (Number.isFinite(asNum) && asNum > 0) {
    return Math.ceil(asNum);
  }
  const asDate = Date.parse(headerValue);
  if (!Number.isNaN(asDate)) {
    const diff = Math.ceil((asDate - Date.now()) / 1000);
    return diff > 0 ? diff : null;
  }
  return null;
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
    const retryAfter = parseRetryAfterSeconds(
      response.headers.get("Retry-After"),
      data?.retry_after
    );
    const err = new ApiError(message, response.status, data?.details || null, {
      retryAfter,
      code: data?.code || null,
    });
    if (data?.masked_email) {
      err.masked_email = data.masked_email;
    }
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(
        new CustomEvent("asp:session-unauthorized", {
          detail: { path, status: 401, code: data?.code || null },
        })
      );
    }
    throw err;
  }

  return data;
}

export async function apiDownloadBlob(path, { method = "POST", body, headers = {} } = {}) {
  const upperMethod = method.toUpperCase();
  const requestHeaders = { ...headers };
  if (STATE_CHANGING_METHODS.has(upperMethod)) {
    requestHeaders["X-CSRFToken"] = await fetchCsrfToken();
  }
  const init = {
    method: upperMethod,
    credentials: "include",
    headers: requestHeaders,
  };
  if (body !== undefined) {
    requestHeaders["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let data = null;
    const ct = response.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await response.json();
    }
    const err = new ApiError(
      data?.error || `Request failed with status ${response.status}.`,
      response.status,
      data?.details || null,
      { code: data?.code || null }
    );
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(
        new CustomEvent("asp:session-unauthorized", {
          detail: { path, status: 401, code: data?.code || null },
        })
      );
    }
    throw err;
  }
  const blob = await response.blob();
  const disp = response.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename="?([^";]+)"?/i);
  return { blob, filename: match ? match[1] : "ai-study-pal-export.zip" };
}
