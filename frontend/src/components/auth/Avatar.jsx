import { useEffect, useState } from "react";

export function getUserInitials(name) {
  if (!name || typeof name !== "string") return "AS";
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "AS";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] || ""}${parts[parts.length - 1][0] || ""}`.toUpperCase();
}

const SIZE_CLASSES = {
  xs: "h-7 w-7 text-[11px]",
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-14 w-14 text-base",
  xl: "h-18 w-18 text-xl",
};

/**
 * Reusable user avatar with automatic fallback to crisp monogram initials.
 */
export function Avatar({
  user,
  size = "md",
  roundedClass = "rounded-full",
  className = "",
  alt,
}) {
  const [imgFailed, setImgFailed] = useState(false);
  const avatarUrl = user?.avatar_url || "";

  useEffect(() => {
    setImgFailed(false);
  }, [avatarUrl]);

  const sizeClass = SIZE_CLASSES[size] || SIZE_CLASSES.md;
  const displayAlt = alt || `${user?.name || "Student"} avatar`;

  if (avatarUrl && !imgFailed) {
    return (
      <span
        className={`relative inline-flex shrink-0 overflow-hidden border border-accent/25 bg-accent-soft ${roundedClass} ${sizeClass} ${className}`}
      >
        <img
          src={avatarUrl}
          alt={displayAlt}
          onError={() => setImgFailed(true)}
          className="h-full w-full object-cover"
          loading="lazy"
        />
      </span>
    );
  }

  return (
    <span
      aria-hidden={alt ? undefined : "true"}
      className={`inline-flex shrink-0 items-center justify-center border border-accent/25 bg-accent-soft font-semibold text-accent-text select-none ${roundedClass} ${sizeClass} ${className}`}
    >
      {getUserInitials(user?.name)}
    </span>
  );
}
