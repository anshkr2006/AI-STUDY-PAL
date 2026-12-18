import { apiRequest } from "./client";

export function listQuestionBank(subjectId = "") {
  const query = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/quizzes/questions${query}`);
}

export function createManualQuestion(payload) {
  return apiRequest("/api/quizzes/questions", {
    method: "POST",
    body: payload,
  });
}

export function startQuiz(payload) {
  return apiRequest("/api/quizzes/start", {
    method: "POST",
    body: payload,
  });
}

export function submitQuiz(attemptId, { answers, durationSeconds }) {
  return apiRequest(`/api/quizzes/attempts/${attemptId}/submit`, {
    method: "POST",
    body: { answers, duration_seconds: durationSeconds },
  });
}

export function listQuizAttempts(subjectId = "") {
  const query = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/quizzes/attempts${query}`);
}
