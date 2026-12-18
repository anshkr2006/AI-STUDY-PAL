import { apiRequest } from "./client";

export function listSubjects({ search = "", semester = "" } = {}) {
  const params = new URLSearchParams();
  if (search.trim()) params.set("search", search.trim());
  if (semester.trim()) params.set("semester", semester.trim());
  const query = params.toString();
  return apiRequest(`/api/subjects${query ? `?${query}` : ""}`);
}

export function getSubject(subjectId) {
  return apiRequest(`/api/subjects/${subjectId}`);
}

export function createSubject(payload) {
  return apiRequest("/api/subjects", {
    method: "POST",
    body: payload,
  });
}

export function updateSubject(subjectId, payload) {
  return apiRequest(`/api/subjects/${subjectId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deleteSubject(subjectId) {
  return apiRequest(`/api/subjects/${subjectId}`, {
    method: "DELETE",
  });
}
