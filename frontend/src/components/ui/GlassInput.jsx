import { Check } from "lucide-react";

export function GlassInput({ className = "", ...props }) {
  return (
    <input
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    />
  );
}

export function GlassTextarea({ className = "", ...props }) {
  return (
    <textarea
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    />
  );
}

export function GlassSelect({ className = "", children, ...props }) {
  return (
    <select
      className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${className}`}
      {...props}
    >
      {children}
    </select>
  );
}

export function GlassCheckbox({
  id,
  name,
  checked,
  onChange,
  label,
  className = "",
}) {
  return (
    <label
      htmlFor={id}
      className={`flex items-start gap-3 text-xs text-text-muted cursor-pointer select-none ${className}`}
    >
      <span className="relative mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center">
        <input
          id={id}
          name={name || id}
          type="checkbox"
          checked={checked}
          onChange={onChange}
          className="peer sr-only"
        />
        <span
          aria-hidden="true"
          className={`flex h-5 w-5 items-center justify-center rounded-md border transition duration-150 peer-focus-visible:ring-2 peer-focus-visible:ring-accent ${
            checked
              ? "border-accent bg-accent text-white shadow-[0_4px_12px_-3px_var(--accent-glow)]"
              : "border-border-token bg-[var(--glass-bg-subtle)] text-transparent hover:border-[var(--border-strong)]"
          }`}
        >
          <Check className="h-3.5 w-3.5" strokeWidth={2.5} />
        </span>
      </span>
      <span className="leading-relaxed">{label}</span>
    </label>
  );
}
