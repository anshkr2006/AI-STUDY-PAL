import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * Reads optional `?subject_id=...&topic=...` route query parameters once per URL key.
 * - Never overwrites manual selections after initial application.
 * - Validates subject_id strictly against loaded user-owned subjects when available.
 * - Never triggers sessions, quizzes, AI calls, or DB mutations automatically.
 */
export function useRouteContextParams({
  subjects = [],
  onApplySubject,
  onApplyTopic,
}) {
  const [searchParams] = useSearchParams();
  const appliedKeyRef = useRef("");

  const rawSubjectId = (searchParams.get("subject_id") || "").trim();
  const rawTopic = (searchParams.get("topic") || "").trim();
  const urlKey = `${rawSubjectId}::${rawTopic}`;

  useEffect(() => {
    if (!rawSubjectId && !rawTopic) return;
    // Wait for subjects list when a subject_id is supplied so invalid/unauthorized IDs are ignored safely.
    if (rawSubjectId && subjects.length === 0) return;
    if (appliedKeyRef.current === urlKey) return;
    appliedKeyRef.current = urlKey;

    if (rawSubjectId && typeof onApplySubject === "function") {
      const match = subjects.find((s) => String(s.id) === rawSubjectId);
      if (match) {
        onApplySubject(String(match.id), match);
      }
    }
    if (rawTopic && typeof onApplyTopic === "function") {
      onApplyTopic(rawTopic);
    }
  }, [rawSubjectId, rawTopic, subjects, urlKey, onApplySubject, onApplyTopic]);

  return { rawSubjectId, rawTopic };
}
