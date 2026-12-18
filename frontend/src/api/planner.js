import { apiRequest } from "./client";

export function listPlans() {
  return apiRequest("/api/planner/plans");
}

export function createPlan(payload) {
  return apiRequest("/api/planner/plans", {
    method: "POST",
    body: payload,
  });
}

export function updatePlanTaskStatus(taskId, status) {
  return apiRequest(`/api/planner/tasks/${taskId}`, {
    method: "PATCH",
    body: { status },
  });
}

export function reschedulePlan(planId) {
  return apiRequest(`/api/planner/plans/${planId}/reschedule`, {
    method: "POST",
  });
}

export function deletePlan(planId) {
  return apiRequest(`/api/planner/plans/${planId}`, {
    method: "DELETE",
  });
}
