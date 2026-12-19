const TONE_CLASSES = {
  accent: "bg-accent-soft text-accent border border-accent/25",
  success: "bg-emerald-500/15 text-emerald-500 dark:text-emerald-300 border border-emerald-500/25",
  warning: "bg-amber-500/15 text-amber-600 dark:text-amber-300 border border-amber-500/25",
  danger: "bg-rose-500/15 text-rose-600 dark:text-rose-300 border border-rose-500/25",
  neutral: "bg-[var(--glass-bg-subtle)] text-text-muted border border-border-token",
};

export function Badge({ children, tone = "neutral", className = "" }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
        TONE_CLASSES[tone] || TONE_CLASSES.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}
