import { apiRequest } from "./client";

export function getWeaknessAnalysis(subjectId) {
  return apiRequest(`/api/weakness/subjects/${subjectId}/analysis`);
}

export function addPrerequisite({ subjectId, prerequisiteTopic, topicName }) {
  return apiRequest("/api/weakness/prerequisites", {
    method: "POST",
    body: {
      subject_id: Number(subjectId),
      prerequisite_topic: prerequisiteTopic,
      topic_name: topicName,
    },
  });
}

export function deletePrerequisite(prereqId) {
  return apiRequest(`/api/weakness/prerequisites/${prereqId}`, {
    method: "DELETE",
  });
}
