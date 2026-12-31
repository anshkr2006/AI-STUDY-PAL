export function FormField({
  id,
  name,
  label,
  type = "text",
  value,
  onChange,
  onBlur,
  autoComplete,
  placeholder,
  hint,
  error,
  required = false,
  spellCheck,
  enterKeyHint,
  inputRef,
}) {
  const hintId = hint ? `${id}-hint` : null;
  const errorId = error ? `${id}-error` : null;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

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

      <input
        ref={inputRef}
        id={id}
        name={name || id}
        type={type}
        value={value}
        onChange={onChange}
        onBlur={onBlur}
        autoComplete={autoComplete}
        placeholder={placeholder}
        required={required}
        spellCheck={spellCheck}
        enterKeyHint={enterKeyHint}
        aria-invalid={error ? "true" : "false"}
        aria-describedby={describedBy}
        className={`glass-input w-full rounded-xl px-3.5 py-2.5 text-sm ${
          error ? "border-rose-500/80 focus:border-rose-400 focus:shadow-[0_0_0_3px_rgba(244,63,94,0.18)]" : ""
        }`}
      />

      {error && (
        <p id={errorId} className="text-xs text-rose-400" role="status">
          {error}
        </p>
      )}
    </div>
  );
}
