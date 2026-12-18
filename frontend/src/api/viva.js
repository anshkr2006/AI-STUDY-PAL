import { apiRequest } from "./client";

export function listVivaSessions() {
  return apiRequest("/api/viva/sessions");
}

export function startVivaSession(payload) {
  return apiRequest("/api/viva/sessions", {
    method: "POST",
    body: payload,
  });
}

export function submitVivaAnswer(sessionId, answer) {
  return apiRequest(`/api/viva/sessions/${sessionId}/answer`, {
    method: "POST",
    body: { answer },
  });
}

export function completeVivaSession(sessionId) {
  return apiRequest(`/api/viva/sessions/${sessionId}/complete`, {
    method: "POST",
  });
}
