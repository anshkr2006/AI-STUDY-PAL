import { useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import {
  STRENGTH_LEVELS,
  estimatePasswordStrength,
} from "../utils/passwordStrength";

/**
 * Compact, accessible real-time password strength meter for new-password fields.
 * - Advisory only; never alters mandatory backend validation.
 * - Respects prefers-reduced-motion.
 */
export function PasswordStrengthMeter({
  id = "password-strength-meter",
  password = "",
  userContext,
  minLength = 8,
  estimator = estimatePasswordStrength,
}) {
  const prefersReducedMotion = useReducedMotion();
  const [result, setResult] = useState(null);
  const [announcedLabel, setAnnouncedLabel] = useState("");
  const seqRef = useRef(0);
  const prevScoreRef = useRef(null);

  const nameCtx = userContext?.name || "";
  const emailCtx = userContext?.email || "";

  useEffect(() => {
    const seq = ++seqRef.current;
    if (!password) {
      setResult(null);
      prevScoreRef.current = null;
      setAnnouncedLabel("");
      return undefined;
    }

    Promise.resolve(
      estimator(password, { name: nameCtx, email: emailCtx }, minLength)
    )
      .then((res) => {
        if (seqRef.current !== seq) return;
        setResult(res);
        if (res && !res.unavailable && typeof res.score === "number") {
          if (prevScoreRef.current !== res.score) {
            prevScoreRef.current = res.score;
            const lvl = STRENGTH_LEVELS[res.score];
            if (lvl) {
              setAnnouncedLabel(`Password strength: ${lvl.label}`);
            }
          }
        }
      })
      .catch(() => {
        if (seqRef.current !== seq) return;
        setResult({
          score: null,
          suggestion: "",
          meetsMinLength: password.length >= minLength,
          unavailable: true,
        });
      });

    return () => {
      seqRef.current += 1;
    };
  }, [password, nameCtx, emailCtx, minLength, estimator]);

  const isEmpty = !password;
  const isUnavailable = Boolean(result?.unavailable);
  const hasScore = !isEmpty && !isUnavailable && typeof result?.score === "number";
  const level = hasScore ? STRENGTH_LEVELS[result.score] : null;

  const fillWidth = level ? `${level.fillPercent}%` : "0%";
  const valueNow = level ? level.score : 0;
  const valueText = isEmpty
    ? "No password entered"
    : isUnavailable
    ? "Strength check unavailable"
    : level
    ? `${level.label}${result?.suggestion ? `. ${result.suggestion}` : ""}`
    : "Checking password strength";

  return (
    <div id={id} className="mt-2 space-y-1.5" data-testid="password-strength-meter">
      <div
        role="meter"
        aria-label="Password strength"
        aria-valuemin={0}
        aria-valuemax={4}
        aria-valuenow={valueNow}
        aria-valuetext={valueText}
        className="h-1.5 w-full overflow-hidden rounded-full bg-border-token/50"
      >
        <div
          data-testid="password-strength-fill"
          data-reduced-motion={prefersReducedMotion ? "true" : "false"}
          style={{ width: fillWidth }}
          className={`h-full rounded-full ${
            prefersReducedMotion
              ? "transition-none"
              : "motion-safe:transition-[width,background-color] motion-safe:duration-250 motion-safe:ease-out motion-reduce:transition-none"
          } ${level ? level.barClass : "bg-transparent"}`}
        />
      </div>

      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="text-text-muted font-medium">Password strength</span>
        <span
          data-testid="password-strength-label"
          className={`font-semibold ${
            level ? level.textClass : "text-text-muted"
          }`}
        >
          {isEmpty
            ? "Enter a password"
            : isUnavailable
            ? "Unavailable"
            : level
            ? level.label
            : "Checking..."}
        </span>
      </div>

      <p
        data-testid="password-strength-suggestion"
        className="min-h-[1rem] text-[11px] leading-snug text-text-muted"
      >
        {!isEmpty && !isUnavailable && result?.suggestion
          ? result.suggestion
          : ""}
      </p>

      <span className="sr-only" aria-live="polite" aria-atomic="true">
        {announcedLabel}
      </span>
    </div>
  );
}
