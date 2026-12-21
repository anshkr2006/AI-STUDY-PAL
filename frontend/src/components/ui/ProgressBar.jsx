import { m } from "framer-motion";
import { APPLE_EASE } from "../../lib/motion";

const BAR_COLORS = {
  accent: "bg-accent",
  success: "bg-emerald-600 dark:bg-emerald-400",
  warning: "bg-[#FF6838] dark:bg-[#ff895e]",
  danger: "bg-rose-600 dark:bg-rose-400",
};

export function ProgressBar({
  value = 0,
  label = "Progress",
  tone = "accent",
  className = "h-2 w-full",
  barClassName = "",
}) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0)) / 100;
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(clamped * 100)}
      aria-valuemin={0}
      aria-valuemax={100}
      className={`overflow-hidden rounded-full bg-[var(--glass-bg-subtle)] border border-border-token/40 ${className}`}
    >
      <m.div
        initial={{ scaleX: 0 }}
        whileInView={{ scaleX: clamped }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.6, ease: APPLE_EASE }}
        className={`h-full w-full origin-left rounded-full ${
          barClassName || BAR_COLORS[tone] || BAR_COLORS.accent
        }`}
      />
    </div>
  );
}
