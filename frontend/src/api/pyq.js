import { apiRequest } from "./client";

export function runPyqAnalysis({ subjectId, documentIds }) {
  return apiRequest("/api/pyq/analyze", {
    method: "POST",
    body: {
      subject_id: Number(subjectId),
      document_ids: documentIds.map(Number),
    },
  });
}

export function listPyqAnalyses(subjectId = "") {
  const query = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/pyq/analyses${query}`);
}

export function getPyqAnalysis(analysisId) {
  return apiRequest(`/api/pyq/analyses/${analysisId}`);
}

export function updatePyqQuestion(questionId, payload) {
  return apiRequest(`/api/pyq/questions/${questionId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deletePyqAnalysis(analysisId) {
  return apiRequest(`/api/pyq/analyses/${analysisId}`, {
    method: "DELETE",
  });
}
