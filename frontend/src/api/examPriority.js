import { apiRequest } from "./client";

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "" && v !== false) {
      qs.set(k, String(v));
    }
  });
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export function getExamPriorityOverview(params = {}) {
  return apiRequest(`/api/exam-priority/overview${buildQuery(params)}`);
}

export function getExamPriorityTopics(params = {}) {
  return apiRequest(`/api/exam-priority/topics${buildQuery(params)}`);
}

export function previewExamStudyPlan(payload = {}) {
  return apiRequest("/api/exam-priority/preview", {
    method: "POST",
    body: payload,
  });
}
