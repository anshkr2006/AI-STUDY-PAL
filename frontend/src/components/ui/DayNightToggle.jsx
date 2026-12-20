import { m } from "framer-motion";
import { useTheme } from "../../context/ThemeContext";

const SWITCH_SPRING = {
  type: "spring",
  stiffness: 260,
  damping: 26,
  mass: 0.9,
};

const STARS = [
  { cx: 11, cy: 9, r: 1.15, opacity: 0.95 },
  { cx: 19, cy: 7, r: 0.85, opacity: 0.72 },
  { cx: 15, cy: 16, r: 0.9, opacity: 0.8 },
  { cx: 24, cy: 13.5, r: 0.75, opacity: 0.65 },
  { cx: 9, cy: 21, r: 0.8, opacity: 0.7 },
  { cx: 20, cy: 22.5, r: 1.05, opacity: 0.88 },
];

export function DayNightToggle({ className = "", compact = false }) {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  const width = compact ? 56 : 60;
  const height = compact ? 28 : 30;
  const travel = width - height;

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      title={isDark ? "Switch to light mode" : "Switch to dark mode"}
      onClick={toggleTheme}
      className={`group relative inline-flex shrink-0 items-center justify-center rounded-full cursor-pointer select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)] before:absolute before:-inset-1.5 before:content-[''] ${className}`}
      style={{ width, height }}
    >
      {/* Sky Track */}
      <span
        aria-hidden="true"
        className="relative block h-full w-full overflow-hidden rounded-full border transition-[background,border-color,box-shadow] duration-[520ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
        style={{
          background: isDark
            ? "linear-gradient(135deg, #162447 0%, #243b6b 55%, #2f4d86 100%)"
            : "linear-gradient(135deg, #38a5eb 0%, #56b8f5 55%, #78ccf9 100%)",
          borderColor: isDark
            ? "rgba(148, 163, 184, 0.28)"
            : "rgba(255, 255, 255, 0.55)",
          boxShadow: isDark
            ? "inset 0 2px 5px rgba(2, 6, 23, 0.55), 0 4px 14px -6px rgba(15, 23, 42, 0.65)"
            : "inset 0 2px 5px rgba(14, 116, 144, 0.28), 0 4px 14px -6px rgba(56, 189, 248, 0.55)",
        }}
      >
        {/* Subtle inner atmospheric radial glow behind active celestial body */}
        <m.span
          aria-hidden="true"
          className="pointer-events-none absolute -top-3 -bottom-3 w-12 rounded-full"
          animate={{
            x: isDark ? width - 38 : -10,
            background: isDark
              ? "radial-gradient(circle, rgba(226,232,240,0.22) 0%, rgba(148,163,184,0.08) 45%, transparent 72%)"
              : "radial-gradient(circle, rgba(254,240,138,0.45) 0%, rgba(253,224,71,0.16) 45%, transparent 72%)",
          }}
          transition={SWITCH_SPRING}
        />

        {/* Stars (Dark mode) */}
        <m.svg
          aria-hidden="true"
          viewBox="0 0 60 30"
          className="pointer-events-none absolute inset-0 h-full w-full"
          initial={false}
          animate={{
            opacity: isDark ? 1 : 0,
            y: isDark ? 0 : 8,
            scale: isDark ? 1 : 0.85,
          }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
        >
          {STARS.map((star, idx) => (
            <circle
              key={idx}
              cx={star.cx}
              cy={star.cy}
              r={star.r}
              fill="#e2e8f0"
              opacity={star.opacity}
            />
          ))}
        </m.svg>

        {/* Clouds (Light mode) */}
        <m.svg
          aria-hidden="true"
          viewBox="0 0 60 30"
          className="pointer-events-none absolute inset-0 h-full w-full"
          initial={false}
          animate={{
            opacity: isDark ? 0 : 1,
            y: isDark ? 10 : 0,
            x: isDark ? 6 : 0,
          }}
          transition={{ duration: 0.48, ease: [0.22, 1, 0.36, 1] }}
        >
          {/* Distant translucent cloud layer */}
          <path
            d="M27 31c0-4.2 3.4-7.5 7.6-7.5 1.8 0 3.5.6 4.8 1.7a6.5 6.5 0 0 1 11.4 3.2c2.8.2 5 2.4 5.2 5.2H27Z"
            fill="rgba(255,255,255,0.42)"
          />
          {/* Crisp foreground cloud */}
          <path
            d="M32.5 30.5c0-3.3 2.7-6 6-6 1.2 0 2.3.3 3.2 1a5.8 5.8 0 0 1 10.6 1.8c2.6.2 4.7 2.1 5 4.7H32.5Z"
            fill="#ffffff"
          />
        </m.svg>

        {/* Sun / Moon Layered Halo & Disc */}
        <m.span
          aria-hidden="true"
          className="absolute top-[3px] left-[3px] flex items-center justify-center rounded-full"
          style={{
            width: height - 6,
            height: height - 6,
          }}
          initial={false}
          animate={{ x: isDark ? travel : 0 }}
          transition={SWITCH_SPRING}
        >
          {/* Soft layered glow ring */}
          <m.span
            className="absolute -inset-[5px] rounded-full transition-colors duration-[520ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
            style={{
              backgroundColor: isDark
                ? "rgba(226, 232, 240, 0.14)"
                : "rgba(255, 255, 255, 0.24)",
            }}
          />
          {/* Celestial Body */}
          <m.span
            className="relative h-full w-full overflow-hidden rounded-full transition-[background,box-shadow] duration-[520ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
            animate={{ rotate: isDark ? 18 : 0 }}
            transition={SWITCH_SPRING}
            style={{
              background: isDark
                ? "radial-gradient(circle at 35% 35%, #faf6df 0%, #ede6c4 65%, #d6ceaa 100%)"
                : "radial-gradient(circle at 35% 35%, #fde68a 0%, #facc15 62%, #eab308 100%)",
              boxShadow: isDark
                ? "0 0 10px rgba(248, 250, 252, 0.35), inset -2px -2px 4px rgba(100, 116, 139, 0.25)"
                : "0 0 10px rgba(250, 204, 21, 0.65), inset -2px -2px 4px rgba(202, 138, 4, 0.35)",
            }}
          >
            {/* Moon Craters */}
            <m.svg
              viewBox="0 0 24 24"
              className="absolute inset-0 h-full w-full"
              initial={false}
              animate={{
                opacity: isDark ? 1 : 0,
                scale: isDark ? 1 : 0.6,
              }}
              transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
            >
              <circle cx="8.5" cy="9" r="2.6" fill="rgba(148, 163, 184, 0.42)" />
              <circle cx="15.5" cy="14" r="2.1" fill="rgba(148, 163, 184, 0.38)" />
              <circle cx="11" cy="17.5" r="1.4" fill="rgba(148, 163, 184, 0.34)" />
              <circle cx="15" cy="6.8" r="1.0" fill="rgba(148, 163, 184, 0.28)" />
            </m.svg>
          </m.span>
        </m.span>
      </span>
    </button>
  );
}
