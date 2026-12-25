import { useRef, useState } from "react";

/**
 * Single accessible numeric OTP input styled as six separated digit boxes.
 * Supports native paste, mobile one-time-code autofill, keyboard navigation, and screen readers.
 */
export function OtpCodeInput({
  id = "otp-code",
  value = "",
  onChange,
  length = 6,
  disabled = false,
  error = "",
  ariaLabel = "6-digit verification code",
}) {
  const inputRef = useRef(null);
  const [focused, setFocused] = useState(false);

  const digits = String(value || "")
    .replace(/\D/g, "")
    .slice(0, length);

  const handleInputChange = (event) => {
    const next = event.target.value.replace(/\D/g, "").slice(0, length);
    onChange?.(next);
  };

  const handleBoxClick = () => {
    inputRef.current?.focus();
  };

  const activeIndex = Math.min(digits.length, length - 1);

  return (
    <div className="w-full">
      <div
        className="relative"
        onClick={handleBoxClick}
      >
        <input
          ref={inputRef}
          id={id}
          name="otp"
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          autoComplete="one-time-code"
          maxLength={length}
          value={digits}
          onChange={handleInputChange}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          disabled={disabled}
          aria-label={ariaLabel}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          className="peer absolute inset-0 z-10 h-full w-full cursor-text opacity-0"
        />

        <div
          aria-hidden="true"
          className="grid grid-cols-6 gap-2 sm:gap-3"
        >
          {Array.from({ length }).map((_, idx) => {
            const char = digits[idx] || "";
            const isCurrent = focused && idx === activeIndex;
            const hasChar = Boolean(char);
            return (
              <div
                key={idx}
                className={`flex h-12 sm:h-14 items-center justify-center rounded-xl border text-lg sm:text-xl font-bold font-mono transition-colors ${
                  error
                    ? "border-rose-500/70 bg-rose-500/5 text-text"
                    : isCurrent
                    ? "border-[#073DF3] ring-2 ring-[#073DF3]/30 bg-surface-elevated text-text"
                    : hasChar
                    ? "border-[#073DF3]/55 bg-surface-elevated text-text"
                    : "border-border bg-surface-elevated/60 text-text-muted"
                } ${disabled ? "opacity-60" : ""}`}
              >
                {char}
              </div>
            );
          })}
        </div>
      </div>

      {error && (
        <p
          id={`${id}-error`}
          role="alert"
          className="mt-2 text-xs font-medium text-rose-600 dark:text-rose-400"
        >
          {error}
        </p>
      )}
    </div>
  );
}
