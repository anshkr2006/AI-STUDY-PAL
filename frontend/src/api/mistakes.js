import { apiRequest } from "./client";

export function listMistakes({
  subjectId = "",
  topic = "",
  status = "",
  repeated = false,
  search = "",
  sort = "recent",
  page = 1,
  perPage = 20,
} = {}) {
  const params = new URLSearchParams();
  if (subjectId) params.set("subject_id", String(subjectId));
  if (topic.trim()) params.set("topic", topic.trim());
  if (status) params.set("status", status);
  if (repeated) params.set("repeated", "true");
  if (search.trim()) params.set("search", search.trim());
  if (sort) params.set("sort", sort);
  params.set("page", String(page));
  params.set("per_page", String(perPage));
  return apiRequest(`/api/mistakes?${params.toString()}`);
}

export function getMistakeSummary() {
  return apiRequest("/api/mistakes/summary");
}

export function getMistakeDetail(mistakeId) {
  return apiRequest(`/api/mistakes/${mistakeId}`);
}

export function startMistakeRetry(mistakeId) {
  return apiRequest(`/api/mistakes/${mistakeId}/retry/start`, {
    method: "POST",
  });
}

export function startBatchMistakeRetry({
  subjectId = "",
  topic = "",
  status = "",
  repeatedOnly = false,
  limit = 10,
} = {}) {
  const body = { limit, repeated_only: Boolean(repeatedOnly) };
  if (subjectId) body.subject_id = Number(subjectId);
  if (topic.trim()) body.topic = topic.trim();
  if (status) body.status = status;
  return apiRequest("/api/mistakes/retry/batch/start", {
    method: "POST",
    body,
  });
}

export function submitMistakeRetry(sessionId, selectedSlot) {
  return apiRequest(`/api/mistakes/retry/${sessionId}/submit`, {
    method: "POST",
    body: { selected_slot: selectedSlot },
  });
}

export function reopenMistake(mistakeId) {
  return apiRequest(`/api/mistakes/${mistakeId}/reopen`, {
    method: "POST",
  });
}

export function addMistakeToFlashcards(mistakeId) {
  return apiRequest(`/api/mistakes/${mistakeId}/flashcard`, {
    method: "POST",
  });
}
