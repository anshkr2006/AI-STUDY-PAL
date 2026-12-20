import { useEffect, useState } from "react";
import { getSyllabusAnalysis, listSyllabusAnalyses } from "../api/syllabus";

/**
 * Loads canonical syllabus topic names for a subject so Quiz, Viva, and Revision
 * can offer searchable autocomplete suggestions while preserving custom topic input.
 */
export function useSyllabusTopicOptions(subjectId) {
  const [topics, setTopics] = useState([]);

  useEffect(() => {
    if (!subjectId) {
      setTopics([]);
      return undefined;
    }
    let active = true;
    listSyllabusAnalyses(subjectId)
      .then((res) => {
        const latest = res?.analyses?.[0];
        if (!latest?.id) {
          if (active) setTopics([]);
          return null;
        }
        return getSyllabusAnalysis(latest.id);
      })
      .then((detail) => {
        if (!active || !detail?.analysis?.topics) return;
        const unique = Array.from(
          new Set(
            detail.analysis.topics
              .map((t) => String(t.topic_name || "").trim())
              .filter(Boolean)
          )
        );
        setTopics(unique);
      })
      .catch(() => {
        if (active) setTopics([]);
      });
    return () => {
      active = false;
    };
  }, [subjectId]);

  return topics;
}
