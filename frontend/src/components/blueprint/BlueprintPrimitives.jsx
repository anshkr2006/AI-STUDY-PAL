import { m } from "framer-motion";
import { forwardRef } from "react";
import { APPLE_SPRING } from "../../lib/motion";

export function BlueprintPageHeader({ eyebrow, title, description, actions, className = "" }) {
  return (
    <div className={`flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between ${className}`}>
      <div className="min-w-0">
        {eyebrow && (
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-accent-text">
            {eyebrow}
          </p>
        )}
        <h2 className="mt-1 font-display text-2xl sm:text-[1.75rem] font-bold tracking-tight text-text-primary">
          {title}
        </h2>
        {description && (
          <p className="mt-1 text-sm text-text-muted max-w-2xl">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
  );
}

export function BlueprintPanel({
  children,
  className = "",
  cobalt = false,
  hover = false,
  as = "div",
  ...props
}) {
  const base = cobalt
    ? "bp-cobalt-panel relative overflow-hidden rounded-2xl"
    : "bp-workspace-surface rounded-2xl";

  if (hover) {
    return (
      <m.div
        whileHover={{ y: -2 }}
        transition={APPLE_SPRING}
        className={`${base} transition-colors duration-150 hover:border-[var(--border-strong)] ${className}`}
        {...props}
      >
        {children}
      </m.div>
    );
  }

  const Tag = as;
  return (
    <Tag className={`${base} ${className}`} {...props}>
      {children}
    </Tag>
  );
}

const BUTTON_VARIANTS = {
  primary:
    "bg-accent text-white border border-transparent hover:bg-accent-hover shadow-[0_8px_20px_-10px_var(--accent-glow)]",
  dark: "bg-text-primary text-surface border border-transparent hover:opacity-90",
  secondary:
    "bg-surface-elevated text-text-primary border border-border-strong hover:border-accent hover:bg-accent-soft",
  danger:
    "bg-rose-500/12 text-rose-700 dark:text-rose-200 border border-rose-500/30 hover:bg-rose-500/20",
  ghost:
    "bg-transparent text-text-muted border border-transparent hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary",
};

const BUTTON_SIZES = {
  sm: "px-3 py-1.5 text-xs rounded-lg",
  md: "px-4 py-2 text-sm rounded-xl",
  lg: "px-5 py-2.5 text-sm rounded-full",
};

export function BlueprintButton({
  children,
  variant = "primary",
  size = "md",
  className = "",
  disabled = false,
  type = "button",
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 font-semibold transition-all duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
        BUTTON_VARIANTS[variant] || BUTTON_VARIANTS.primary
      } ${BUTTON_SIZES[size] || BUTTON_SIZES.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export const BlueprintInput = forwardRef(function BlueprintInput(
  { className = "", ...props },
  ref
) {
  return (
    <input
      ref={ref}
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm text-text-primary placeholder:text-text-muted/75 ${className}`}
      {...props}
    />
  );
});

export const BlueprintSelect = forwardRef(function BlueprintSelect(
  { className = "", children, ...props },
  ref
) {
  return (
    <select
      ref={ref}
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm text-text-primary ${className}`}
      {...props}
    >
      {children}
    </select>
  );
});

export function BlueprintStat({ label, value, sublabel, tone = "default", visual, className = "" }) {
  const valueTone =
    tone === "primary"
      ? "text-accent-text"
      : tone === "success"
      ? "text-emerald-700 dark:text-emerald-400"
      : tone === "orange"
      ? "text-[#e25326] dark:text-[#ff895e]"
      : "text-text-primary";

  return (
    <BlueprintPanel hover className={`flex h-full min-h-[116px] flex-col justify-between p-4 sm:p-5 ${className}`}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-xs font-medium text-text-muted">{label}</p>
        {visual && <div className="shrink-0">{visual}</div>}
      </div>
      <div className="mt-2">
        <p className={`font-display text-2xl sm:text-[1.75rem] font-bold tracking-tight tabular-nums ${valueTone}`}>
          {value}
        </p>
        {sublabel && <p className="mt-0.5 text-[11px] text-text-muted">{sublabel}</p>}
      </div>
    </BlueprintPanel>
  );
}

export function BlueprintProgress({ value = 0, tone = "primary", className = "h-2 w-full", label }) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  const fillClass =
    tone === "success"
      ? "bg-emerald-600 dark:bg-emerald-400"
      : tone === "orange"
      ? "bg-[#FF6838]"
      : tone === "danger"
      ? "bg-rose-600 dark:bg-rose-400"
      : "bg-accent";

  return (
    <div
      role="progressbar"
      aria-valuenow={Math.round(clamped)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
      className={`overflow-hidden rounded-full bg-[var(--glass-bg-subtle)] border border-border-token ${className}`}
    >
      <div
        className={`h-full rounded-full transition-[width] duration-500 ease-out ${fillClass}`}
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}

export function BlueprintEmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  className = "",
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border border-dashed border-border-strong bg-[var(--glass-bg-subtle)] px-6 py-10 text-center ${className}`}
    >
      {icon && (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent-text">
          {icon}
        </div>
      )}
      <h4 className="font-display text-sm font-bold text-text-primary">{title}</h4>
      {description && (
        <p className="mt-1 max-w-sm text-xs leading-relaxed text-text-muted">{description}</p>
      )}
      {actionLabel && onAction && (
        <BlueprintButton size="sm" variant="primary" onClick={onAction} className="mt-4">
          {actionLabel}
        </BlueprintButton>
      )}
    </div>
  );
}

export function BlueprintSectionTransition({ children, className = "" }) {
  return (
    <m.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </m.div>
  );
}
