import { OwlLogo } from "./OwlLogo";

/**
 * Horizontal or icon-only AI Study Pal brand lockup.
 * Wordmark always reads "AI Study Pal" with zero version/theme subtitles.
 */
export function BrandLogo({
  size = 36,
  showWordmark = true,
  variant = "rounded",
  interactive = true,
  eyesClosed = false,
  textClassName = "",
  className = "",
  wordmarkStyle,
}) {
  return (
    <span className={`inline-flex items-center gap-2.5 min-w-0 ${className}`}>
      <OwlLogo
        size={size}
        variant={variant}
        interactive={interactive}
        eyesClosed={eyesClosed}
        decorative={showWordmark}
        label="AI Study Pal"
      />
      {showWordmark && (
        <span
          className={`truncate font-display text-base font-bold tracking-tight ${textClassName}`}
          style={wordmarkStyle}
        >
          AI Study Pal
        </span>
      )}
    </span>
  );
}
