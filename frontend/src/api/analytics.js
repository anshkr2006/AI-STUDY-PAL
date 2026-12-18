import { apiRequest } from "./client";

export function getAnalyticsOverview() {
  return apiRequest("/api/analytics/overview");
}
