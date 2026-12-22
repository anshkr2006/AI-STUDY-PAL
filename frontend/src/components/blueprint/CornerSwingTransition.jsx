import { MotionConfigContext, m, useReducedMotion } from "framer-motion";
import { useContext, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

/**
 * CornerSwingTransition (Reference #14 — Corner Swing)
 *
 * Pivots the outgoing dashboard section around its top-left corner (0% 0%)
 * using a scoped View Transition snapshot (`dashboard-content`) while keeping
 * the persistent sidebar, header, and global controls stationary.
 */
export function CornerSwingTransition({ routeKey, children }) {
  const osReducedMotion = useReducedMotion();
  const motionConfig = useContext(MotionConfigContext);
  const prefersReducedMotion =
    Boolean(osReducedMotion) || motionConfig?.reducedMotion === "always";

  const [displayedKey, setDisplayedKey] = useState(routeKey);
  const [fallbackMode, setFallbackMode] = useState(false);
  const isInitialRef = useRef(true);
  const activeTransitionRef = useRef(null);

  useEffect(() => {
    if (isInitialRef.current) {
      isInitialRef.current = false;
      setDisplayedKey(routeKey);
      return;
    }
    if (routeKey === displayedKey) return;

    const isMockExamActive =
      typeof document !== "undefined" &&
      document.body?.dataset?.mockExamActive === "1";
    const supportsViewTransition =
      typeof document !== "undefined" &&
      typeof document.startViewTransition === "function";

    if (prefersReducedMotion || isMockExamActive || !supportsViewTransition) {
      if (activeTransitionRef.current) {
        try {
          activeTransitionRef.current.skipTransition();
        } catch {
          // Ignore already-finished transition
        }
        activeTransitionRef.current = null;
      }
      setFallbackMode(!prefersReducedMotion && !isMockExamActive && !supportsViewTransition);
      setDisplayedKey(routeKey);
      return;
    }

    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      if (activeTransitionRef.current) {
        try {
          activeTransitionRef.current.skipTransition();
        } catch {
          // Ignore already-finished transition
        }
      }

      setFallbackMode(false);
      const rootEl = document.documentElement;
      rootEl.classList.add("dashboard-swing-active");

      try {
        const transition = document.startViewTransition(() => {
          flushSync(() => {
            setDisplayedKey(routeKey);
          });
        });
        activeTransitionRef.current = transition;
        transition.finished.finally(() => {
          if (activeTransitionRef.current === transition) {
            activeTransitionRef.current = null;
          }
          rootEl.classList.remove("dashboard-swing-active");
        });
      } catch {
        rootEl.classList.remove("dashboard-swing-active");
        setDisplayedKey(routeKey);
      }
    });

    return () => {
      cancelled = true;
    };
  }, [routeKey, displayedKey, prefersReducedMotion]);

  useEffect(() => {
    return () => {
      if (typeof document !== "undefined") {
        document.documentElement.classList.remove("dashboard-swing-active");
      }
    };
  }, []);

  const content = typeof children === "function" ? children(displayedKey) : children;

  if (fallbackMode && !prefersReducedMotion) {
    return (
      <m.div
        key={displayedKey}
        data-corner-swing="fallback"
        initial={{ opacity: 0.96, scale: 0.985 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.35, ease: [0.76, 0, 0.24, 1] }}
        className="mx-auto max-w-6xl space-y-6"
      >
        {content}
      </m.div>
    );
  }

  return (
    <div
      data-corner-swing={prefersReducedMotion ? "reduced" : "active"}
      data-route-key={displayedKey}
      className="dashboard-swing-stage mx-auto max-w-6xl space-y-6"
    >
      {content}
    </div>
  );
}
