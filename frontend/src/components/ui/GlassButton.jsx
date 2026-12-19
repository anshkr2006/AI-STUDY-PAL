import { m } from "framer-motion";
import { APPLE_SPRING } from "../../lib/motion";

const VARIANT_CLASSES = {
  primary:
    "bg-accent text-white shadow-[0_8px_24px_-8px_var(--accent-glow)] hover:bg-accent-hover border border-white/15",
  secondary:
    "glass-surface text-text-primary hover:border-[var(--border-strong)]",
  danger:
    "bg-rose-100 dark:bg-rose-500/15 text-rose-800 dark:text-rose-200 border border-rose-300 dark:border-rose-500/35 hover:bg-rose-200 dark:hover:bg-rose-500/25",
  ghost:
    "bg-transparent text-text-muted border border-transparent hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary",
};

const SIZE_CLASSES = {
  sm: "px-3 py-1.5 text-xs rounded-xl",
  md: "px-4 py-2.5 text-sm rounded-xl",
  lg: "px-6 py-3 text-sm rounded-2xl",
};

export function GlassButton({
  children,
  variant = "primary",
  size = "md",
  className = "",
  disabled = false,
  type = "button",
  ...props
}) {
  return (
    <m.button
      type={type}
      disabled={disabled}
      whileHover={disabled ? undefined : { scale: 1.02 }}
      whileTap={disabled ? undefined : { scale: 0.97 }}
      transition={APPLE_SPRING}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-colors duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary
      } ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`}
      {...props}
    >
      {children}
    </m.button>
  );
}
