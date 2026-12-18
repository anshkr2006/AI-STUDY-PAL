import { apiRequest } from "./client";

export function getRevisionQueue() {
  return apiRequest("/api/revision/queue");
}

export function createRevisionCard(payload) {
  return apiRequest("/api/revision/cards", {
    method: "POST",
    body: payload,
  });
}

export function generateRevisionCards(payload) {
  return apiRequest("/api/revision/cards/generate", {
    method: "POST",
    body: payload,
  });
}

export function reviewRevisionCard(cardId, quality) {
  return apiRequest(`/api/revision/cards/${cardId}/review`, {
    method: "POST",
    body: { quality },
  });
}

export function deleteRevisionCard(cardId) {
  return apiRequest(`/api/revision/cards/${cardId}`, {
    method: "DELETE",
  });
}
