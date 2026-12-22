import { apiRequest } from "./client";

export function listMockExams() {
  return apiRequest("/api/mock-exams");
}

export function getMockExamPattern(subjectId) {
  return apiRequest(`/api/mock-exams/pattern?subject_id=${encodeURIComponent(subjectId)}`);
}

export function previewMockExam(payload) {
  return apiRequest("/api/mock-exams/preview", { method: "POST", body: payload });
}

export function startMockExam(payload) {
  return apiRequest("/api/mock-exams/start", { method: "POST", body: payload });
}

export function getMockExamAttempt(attemptId) {
  return apiRequest(`/api/mock-exams/attempts/${encodeURIComponent(attemptId)}`);
}

export function saveMockExamResponse(attemptId, questionId, payload) {
  return apiRequest(
    `/api/mock-exams/attempts/${encodeURIComponent(attemptId)}/responses/${encodeURIComponent(questionId)}`,
    { method: "PATCH", body: payload }
  );
}

export function submitMockExamAttempt(attemptId) {
  return apiRequest(`/api/mock-exams/attempts/${encodeURIComponent(attemptId)}/submit`, {
    method: "POST",
    body: {},
  });
}

export function abandonMockExamAttempt(attemptId) {
  return apiRequest(`/api/mock-exams/attempts/${encodeURIComponent(attemptId)}/abandon`, {
    method: "POST",
    body: {},
  });
}
