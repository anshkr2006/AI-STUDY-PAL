import { apiRequest } from "./client";

/**
 * Fetch read-only academic evidence, learning insights, trends, and next action
 * for a single authenticated, user-owned subject.
 */
export function getReadinessOverview(subjectId, { signal } = {}) {
  const params = new URLSearchParams({ subject_id: String(subjectId) });
  return apiRequest(`/api/readiness/overview?${params.toString()}`, { signal });
}
