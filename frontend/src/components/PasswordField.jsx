import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

export function PasswordField({
  id,
  name,
  label,
  value,
  onChange,
  onBlur,
  onFocus,
  autoComplete,
  placeholder,
  hint,
  error,
  describedByIds,
  required = false,
  minLength,
  enterKeyHint,
}) {
  const [visible, setVisible] = useState(false);

  const hintId = hint ? `${id}-hint` : null;
  const errorId = error ? `${id}-error` : null;
  const describedBy =
    [hintId, describedByIds, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className="block text-sm font-medium text-text-primary"
      >
        {label}
      </label>

      {hint && (
        <p id={hintId} className="text-xs text-text-muted">
          {hint}
        </p>
      )}

      <div className="relative">
        <input
          id={id}
          name={name || id}
          type={visible ? "text" : "password"}
          value={value}
          onChange={onChange}
          onBlur={onBlur}
          onFocus={onFocus}
          autoComplete={autoComplete}
          placeholder={placeholder}
          required={required}
          minLength={minLength}
          enterKeyHint={enterKeyHint}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={describedBy}
          className={`glass-input w-full rounded-xl py-2.5 pl-3.5 pr-11 text-sm ${
            error ? "border-rose-500/80 focus:border-rose-400 focus:shadow-[0_0_0_3px_rgba(244,63,94,0.18)]" : ""
          }`}
        />

        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          className="absolute inset-y-0 right-0 flex items-center px-3 text-text-muted hover:text-text-primary transition cursor-pointer"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>

      {error && (
        <p id={errorId} className="text-xs text-rose-400" role="status">
          {error}
        </p>
      )}
    </div>
  );
}
