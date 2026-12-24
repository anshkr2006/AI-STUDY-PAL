import { AspLogo } from "./AspLogo";
import { EyeFollow } from "../ui/EyeFollow";

/**
 * Official horizontal branding lockup:
 * [ASP LOGO] AI Study Pal [INTERACTIVE EYES]
 */
export function BrandLogo({
  size = 42,
  variant = "standalone",
  surface = "auto",
  showWordmark = true,
  showEyes = false,
  eyeSize = "md",
  eyesClosed = false,
  textClassName = "",
  className = "",
  wordmarkStyle,
}) {
  return (
    <span className={`inline-flex items-center gap-2.5 min-w-0 ${className}`}>
      <AspLogo
        size={size}
        variant={variant}
        surface={surface}
        decorative={showWordmark}
        label="AI Study Pal"
      />
      {showWordmark && (
        <span
          className={`truncate font-display font-bold tracking-tight ${textClassName || "text-lg sm:text-[20px]"}`}
          style={wordmarkStyle}
        >
          AI Study Pal
        </span>
      )}
      {showEyes && <EyeFollow size={eyeSize} eyesClosed={eyesClosed} className="ml-0.5" />}
    </span>
  );
}
