import { apiRequest } from "./client";

export function getAdaptiveRecommendations(subjectId = "") {
  const qs = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/adaptive/recommendations${qs}`);
}

export function getAdaptiveProfiles(subjectId = "") {
  const qs = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/adaptive/profiles${qs}`);
}

export function previewAdaptiveSession({
  subjectId = "",
  questionCount = 10,
  focusTopic = "",
  difficulty = "",
} = {}) {
  const body = { question_count: Number(questionCount) || 10 };
  if (subjectId) body.subject_id = Number(subjectId);
  if (focusTopic.trim()) body.focus_topic = focusTopic.trim();
  if (difficulty) body.difficulty = difficulty;
  return apiRequest("/api/adaptive/preview", { method: "POST", body });
}

export function startAdaptiveSession({
  subjectId = "",
  questionCount = 10,
  focusTopic = "",
  difficulty = "",
} = {}) {
  const body = { question_count: Number(questionCount) || 10 };
  if (subjectId) body.subject_id = Number(subjectId);
  if (focusTopic.trim()) body.focus_topic = focusTopic.trim();
  if (difficulty) body.difficulty = difficulty;
  return apiRequest("/api/adaptive/sessions", { method: "POST", body });
}

export function listAdaptiveSessions() {
  return apiRequest("/api/adaptive/sessions");
}

export function getAdaptiveSession(sessionId) {
  return apiRequest(`/api/adaptive/sessions/${sessionId}`);
}

export function submitAdaptiveAnswer(sessionId, itemId, selectedIndex) {
  return apiRequest(`/api/adaptive/sessions/${sessionId}/submit`, {
    method: "POST",
    body: { item_id: itemId, selected_index: selectedIndex },
  });
}

export function abandonAdaptiveSession(sessionId) {
  return apiRequest(`/api/adaptive/sessions/${sessionId}/abandon`, {
    method: "POST",
  });
}
