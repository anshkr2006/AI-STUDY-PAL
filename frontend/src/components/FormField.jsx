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
}) {
  const hintId = hint ? `${id}-hint` : null;
  const errorId = error ? `${id}-error` : null;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className="block text-sm font-medium text-slate-200"
      >
        {label}
      </label>

      {hint && (
        <p id={hintId} className="text-xs text-slate-400">
          {hint}
        </p>
      )}

      <input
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
        className={`w-full rounded-lg border bg-slate-950/90 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 outline-none transition focus:ring-2 ${
          error
            ? "border-rose-500/80 focus:border-rose-400 focus:ring-rose-500/25"
            : "border-slate-700 focus:border-indigo-400 focus:ring-indigo-500/25"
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
