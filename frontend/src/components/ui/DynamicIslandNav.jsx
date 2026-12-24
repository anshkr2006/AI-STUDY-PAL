import { m } from "framer-motion";
import { CircleHelp, LayoutGrid, Workflow } from "lucide-react";
import { useEffect, useState } from "react";

const ISLAND_ITEMS = [
  { id: "features", label: "Features", href: "#features", Icon: LayoutGrid },
  { id: "how-it-works", label: "How It Works", href: "#how-it-works", Icon: Workflow },
  { id: "faq", label: "FAQ", href: "#faq", Icon: CircleHelp },
];

const ISLAND_SPRING = {
  type: "spring",
  stiffness: 420,
  damping: 30,
  mass: 0.72,
};

export function DynamicIslandNav({ className = "" }) {
  const [activeId, setActiveId] = useState("features");
  const [hoveredId, setHoveredId] = useState(null);

  useEffect(() => {
    const sections = ISLAND_ITEMS.map((item) => document.getElementById(item.id)).filter(Boolean);
    if (!sections.length || typeof IntersectionObserver === "undefined") return undefined;

    const visibleRatios = new Map();

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            visibleRatios.set(entry.target.id, entry.intersectionRatio);
          } else {
            visibleRatios.delete(entry.target.id);
          }
        }
        if (visibleRatios.size > 0) {
          let bestId = "";
          let bestRatio = -1;
          for (const [id, ratio] of visibleRatios.entries()) {
            if (ratio > bestRatio) {
              bestRatio = ratio;
              bestId = id;
            }
          }
          if (bestId) setActiveId(bestId);
        }
      },
      {
        rootMargin: "-18% 0px -48% 0px",
        threshold: [0.05, 0.2, 0.4, 0.6],
      }
    );

    sections.forEach((sec) => observer.observe(sec));
    return () => observer.disconnect();
  }, []);

  const handleNavClick = (event, item) => {
    const target = document.getElementById(item.id);
    if (!target) return;
    event.preventDefault();
    setActiveId(item.id);

    const header = document.querySelector("header");
    const offset = (header ? header.getBoundingClientRect().height : 64) + 12;
    const top = Math.max(0, target.getBoundingClientRect().top + window.scrollY - offset);
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({
      top,
      behavior: reduced ? "auto" : "smooth",
    });
    window.history.replaceState(null, "", item.href);
  };

  const pillTargetId = hoveredId ?? activeId;
  const isHoveringAny = hoveredId !== null;

  return (
    <div className={`hidden lg:flex lg:min-w-[340px] items-center justify-center ${className}`}>
      <m.nav
        layout
        transition={ISLAND_SPRING}
        aria-label="Main navigation"
        onMouseLeave={() => setHoveredId(null)}
        className="inline-flex items-center gap-0.5 rounded-full border border-border-token bg-[var(--glass-bg-strong)]/92 px-1.5 py-1 shadow-[var(--glass-shadow-sm)] backdrop-blur-xl"
      >
        {ISLAND_ITEMS.map((item) => {
          const { Icon } = item;
          const isActive = activeId === item.id;
          const isHighlighted = pillTargetId === item.id;
          const isDimmed = isHoveringAny && !isHighlighted;

          return (
            <m.a
              key={item.id}
              layout
              transition={ISLAND_SPRING}
              href={item.href}
              aria-current={isActive ? "location" : undefined}
              onMouseEnter={() => setHoveredId(item.id)}
              onFocus={() => setHoveredId(item.id)}
              onBlur={() => setHoveredId((prev) => (prev === item.id ? null : prev))}
              onClick={(e) => handleNavClick(e, item)}
              style={{
                paddingLeft: isHighlighted ? 16 : isDimmed ? 11 : 13,
                paddingRight: isHighlighted ? 16 : isDimmed ? 11 : 13,
              }}
              className={`group relative inline-flex items-center gap-1.5 rounded-full py-1.5 text-sm font-medium whitespace-nowrap transition-[color,padding,opacity,transform] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)] ${
                isHighlighted
                  ? "text-text-primary opacity-100"
                  : isDimmed
                  ? "text-slate-600 dark:text-slate-300 opacity-75"
                  : "text-slate-600 dark:text-slate-300 opacity-95 hover:text-text-primary"
              }`}
            >
              {isHighlighted && (
                <m.span
                  layoutId="dynamic-island-pill"
                  aria-hidden="true"
                  transition={ISLAND_SPRING}
                  className={`pointer-events-none absolute inset-0 rounded-full ${
                    isActive
                      ? "bg-accent/15 border border-accent/25 dark:bg-white/14 dark:border-white/20"
                      : "bg-slate-900/6 border border-slate-900/12 dark:bg-white/10 dark:border-white/15"
                  } shadow-xs`}
                />
              )}
              <Icon
                className={`relative z-10 h-3.5 w-3.5 shrink-0 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transform-none ${
                  isHighlighted
                    ? "scale-110 text-accent-text"
                    : "scale-100 text-current opacity-80"
                }`}
                aria-hidden="true"
              />
              <span
                className={`relative z-10 inline-block transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transform-none ${
                  isHighlighted ? "scale-[1.03]" : "scale-100"
                }`}
              >
                {item.label}
              </span>
            </m.a>
          );
        })}
      </m.nav>
    </div>
  );
}
