/**
 * Official AI Study Pal Brand Mark — Concept 03: Creative 'ASP' Negative-Space Monogram.
 * Static geometric SVG (interactive eyes remain standalone in EyeFollow.jsx).
 */
export function AspLogo({
  size = 42,
  variant = "standalone",
  surface = "auto",
  decorative = false,
  label = "AI Study Pal logo",
  className = "",
}) {
  const isRounded = variant === "rounded";

  // Standalone colors adapt cleanly between light and dark surfaces, matching Concept 03
  const primaryFill = isRounded
    ? "#FFFFFF"
    : surface === "cobalt"
      ? "#FFFFFF"
      : "#073DF3";

  const secondaryFill = isRounded
    ? "#A8BEFF"
    : surface === "cobalt"
      ? "#A8BEFF"
      : "#5577FF";

  const gapStroke = isRounded
    ? "#073DF3"
    : surface === "cobalt"
      ? "#073DF3"
      : surface === "dark"
        ? "#080D1C"
        : surface === "light"
          ? "#F7F9FF"
          : "var(--bp-bg, var(--surface, #080d1c))";

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 select-none ${className}`}
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : label}
      aria-hidden={decorative ? "true" : undefined}
      data-testid="asp-logo"
      data-variant={variant}
    >
      {isRounded && <rect x="2" y="2" width="60" height="60" rx="16" fill="#073DF3" />}

      {/* Letter P (right): stem + rounded bowl */}
      <path
        d="M36.5 47.5 V20.5 H46.8 C52.8 20.5 56.5 24.0 56.5 29.4 C56.5 34.8 52.8 38.3 46.8 38.3 H42.2 V47.5 H36.5 Z M42.2 25.4 V33.4 H46.4 C49.4 33.4 51.0 31.8 51.0 29.4 C51.0 27.0 49.4 25.4 46.4 25.4 H42.2 Z"
        fill={primaryFill}
      />

      {/* Letter A (left): angled apex + left leg + crossbar */}
      <path
        d="M7.5 47.5 L18.2 16.5 H24.4 L30.2 33.5 L24.8 35.6 L21.3 24.2 L13.8 47.5 H7.5 Z"
        fill={primaryFill}
      />
      <path d="M14.2 36.2 H25.2 L23.5 41.0 H12.6 Z" fill={primaryFill} />

      {/* Negative-space halo under S curve for crisp interlocking separation */}
      <path
        d="M23.5 41.5 C24.8 45.8 28.4 48.2 33.4 48.2 C38.6 48.2 42.4 45.0 42.4 40.4 C42.4 35.8 38.8 33.6 33.0 32.0 L29.2 31.0 C26.4 30.2 25.2 29.0 25.2 27.2 C25.2 24.8 27.5 23.2 30.8 23.2 C33.8 23.2 35.8 24.5 36.8 26.8"
        stroke={gapStroke}
        strokeWidth="9.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Interlocking S ribbon */}
      <path
        d="M23.5 41.5 C24.8 45.8 28.4 48.2 33.4 48.2 C38.6 48.2 42.4 45.0 42.4 40.4 C42.4 35.8 38.8 33.6 33.0 32.0 L29.2 31.0 C26.4 30.2 25.2 29.0 25.2 27.2 C25.2 24.8 27.5 23.2 30.8 23.2 C33.8 23.2 35.8 24.5 36.8 26.8"
        stroke={secondaryFill}
        strokeWidth="5.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
