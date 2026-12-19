import { m } from "framer-motion";
import { APPLE_EASE } from "../../lib/motion";

const BAR_COLORS = {
  accent: "bg-gradient-to-r from-indigo-500 to-violet-500",
  success: "bg-gradient-to-r from-emerald-500 to-teal-400",
  warning: "bg-gradient-to-r from-amber-500 to-orange-400",
  danger: "bg-gradient-to-r from-rose-500 to-pink-400",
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
