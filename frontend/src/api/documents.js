import { apiRequest, ApiError, fetchCsrfToken } from "./client";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export function listDocuments({ subjectId = "", category = "", search = "" } = {}) {
  const params = new URLSearchParams();
  if (subjectId) params.set("subject_id", String(subjectId));
  if (category) params.set("category", category);
  if (search.trim()) params.set("search", search.trim());
  const query = params.toString();
  return apiRequest(`/api/documents${query ? `?${query}` : ""}`);
}

export function getDocument(documentId) {
  return apiRequest(`/api/documents/${documentId}`);
}

export function deleteDocument(documentId) {
  return apiRequest(`/api/documents/${documentId}`, {
    method: "DELETE",
  });
}

export function getDocumentDownloadUrl(documentId) {
  return `${API_BASE_URL}/api/documents/${documentId}/download`;
}

export function getDocumentPreviewUrl(documentId) {
  return `${API_BASE_URL}/api/documents/${documentId}/preview`;
}

export async function uploadDocument({
  file,
  subjectId,
  category,
  title = "",
  onProgress,
}) {
  const csrfToken = await fetchCsrfToken();

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/documents`, true);
    xhr.withCredentials = true;
    xhr.setRequestHeader("X-CSRFToken", csrfToken);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      let data = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        reject(
          new ApiError(
            data?.error || `Upload failed with status ${xhr.status}.`,
            xhr.status,
            data?.details || null
          )
        );
      }
    };

    xhr.onerror = () => {
      reject(new ApiError("Network error occurred during upload.", 0));
    };

    const formData = new FormData();
    formData.append("file", file);
    formData.append("subject_id", String(subjectId));
    formData.append("category", category);
    if (title.trim()) {
      formData.append("title", title.trim());
    }

    xhr.send(formData);
  });
}
