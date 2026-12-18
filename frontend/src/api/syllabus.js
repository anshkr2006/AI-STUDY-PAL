import { apiRequest } from "./client";

export function extractSyllabusTopics(syllabusDocumentId) {
  return apiRequest("/api/syllabus/extract", {
    method: "POST",
    body: { syllabus_document_id: Number(syllabusDocumentId) },
  });
}

export function runSyllabusAnalysis({
  subjectId,
  syllabusDocumentId,
  noteDocumentIds,
  units,
}) {
  return apiRequest("/api/syllabus/analyze", {
    method: "POST",
    body: {
      subject_id: Number(subjectId),
      syllabus_document_id: Number(syllabusDocumentId),
      note_document_ids: noteDocumentIds.map(Number),
      units,
    },
  });
}

export function listSyllabusAnalyses(subjectId = "") {
  const query = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
  return apiRequest(`/api/syllabus/analyses${query}`);
}

export function getSyllabusAnalysis(analysisId) {
  return apiRequest(`/api/syllabus/analyses/${analysisId}`);
}

export function deleteSyllabusAnalysis(analysisId) {
  return apiRequest(`/api/syllabus/analyses/${analysisId}`, {
    method: "DELETE",
  });
}
