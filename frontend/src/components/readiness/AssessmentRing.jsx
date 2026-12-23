import { m, useReducedMotion } from "framer-motion";

/**
 * Animated circular SVG ring representing syllabus assessment breadth
 * (assessed_syllabus_topics / total_syllabus_topics). Never labeled as an
 * exam readiness score or predicted grade.
 */
export function AssessmentRing({
  assessed = 0,
  total = 0,
  percent = null,
  analyzed = false,
  subjectKey = "default",
}) {
  const prefersReducedMotion = useReducedMotion();
  const size = 232;
  const strokeWidth = 18;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  const hasDenominator = analyzed && total > 0 && percent !== null;
  const clampedPct = hasDenominator ? Math.max(0, Math.min(100, Number(percent) || 0)) : 0;
  const targetOffset = circumference - (clampedPct / 100) * circumference;

  const ariaLabel = hasDenominator
    ? `Topics assessed: ${assessed} of ${total} syllabus topics (${clampedPct}% assessment breadth)`
    : "No syllabus data available for assessment breadth";

  return (
    <div className="flex flex-col items-center justify-center py-2">
      <div
        className="relative flex items-center justify-center"
        style={{ width: size, height: size }}
        role="img"
        aria-label={ariaLabel}
      >
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="-rotate-90"
          aria-hidden="true"
        >
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="var(--border)"
            strokeWidth={strokeWidth}
            opacity="0.75"
          />
          {hasDenominator && clampedPct > 0 && (
            <m.circle
              key={`ring-${subjectKey}-${assessed}-${total}`}
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke="var(--accent)"
              strokeWidth={strokeWidth}
              strokeLinecap="round"
              strokeDasharray={circumference}
              initial={
                prefersReducedMotion
                  ? { strokeDashoffset: targetOffset }
                  : { strokeDashoffset: circumference }
              }
              animate={{ strokeDashoffset: targetOffset }}
              transition={
                prefersReducedMotion
                  ? { duration: 0 }
                  : { duration: 0.75, ease: [0.22, 1, 0.36, 1] }
              }
            />
          )}
        </svg>

        <div className="absolute inset-0 flex flex-col items-center justify-center px-6 text-center">
          {hasDenominator ? (
            <>
              <span className="text-base font-semibold text-text-primary leading-tight">
                Topics
              </span>
              <span className="text-base font-semibold text-text-primary leading-tight">
                assessed
              </span>
              <span className="mt-1.5 font-display text-[28px] font-bold tabular-nums text-accent-text leading-none">
                {assessed} of {total}
              </span>
              <span className="mt-1.5 text-xs font-medium tabular-nums text-text-secondary leading-snug">
                {clampedPct}% of syllabus topics assessed
              </span>
            </>
          ) : (
            <>
              <span className="text-sm font-semibold text-text-primary">
                No syllabus data
              </span>
              <span className="mt-1 text-xs text-text-muted leading-snug">
                Analyze a syllabus PDF to measure topic breadth
              </span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
