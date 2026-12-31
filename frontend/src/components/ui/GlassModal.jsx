import { AnimatePresence, m } from "framer-motion";
import { useEffect, useRef } from "react";
import { fadeIn, modalSpring } from "../../lib/motion";

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function GlassModal({
  open,
  onClose,
  title,
  children,
  maxWidth = "max-w-lg",
  className = "",
  initialFocusRef,
}) {
  const panelRef = useRef(null);
  const previousFocusRef = useRef(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const initialFocusRefHolder = useRef(initialFocusRef);
  initialFocusRefHolder.current = initialFocusRef;

  useEffect(() => {
    if (!open) return undefined;
    previousFocusRef.current = document.activeElement;

    const focusTimer = window.requestAnimationFrame(() => {
      const panel = panelRef.current;
      if (!panel) return;
      const customTarget = initialFocusRefHolder.current?.current;
      if (customTarget && typeof customTarget.focus === "function" && panel.contains(customTarget)) {
        customTarget.focus();
        return;
      }
      const focusables = panel.querySelectorAll(FOCUSABLE_SELECTOR);
      if (focusables.length > 0) {
        focusables[0].focus();
      } else {
        panel.focus();
      }
    });

    const handleKey = (e) => {
      if (e.key === "Escape") {
        onCloseRef.current?.();
        return;
      }
      if (e.key === "Tab" && panelRef.current) {
        const focusables = Array.from(
          panelRef.current.querySelectorAll(FOCUSABLE_SELECTOR)
        );
        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", handleKey);
    return () => {
      window.cancelAnimationFrame(focusTimer);
      window.removeEventListener("keydown", handleKey);
      const prev = previousFocusRef.current;
      if (prev && typeof prev.focus === "function") {
        prev.focus();
      }
    };
  }, [open]);

  return (
    <AnimatePresence>
      {open && (
        <m.div
          key="glass-modal-backdrop"
          variants={fadeIn}
          initial="hidden"
          animate="visible"
          exit="exit"
          role="dialog"
          aria-modal="true"
          aria-label={title}
          onClick={onClose}
          style={{ backgroundColor: "var(--modal-overlay)" }}
          className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-[8px] p-4"
        >
          <m.div
            ref={panelRef}
            tabIndex={-1}
            key="glass-modal-panel"
            variants={modalSpring}
            initial="hidden"
            animate="visible"
            exit="exit"
            onClick={(e) => e.stopPropagation()}
            className={`glass-modal w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-3xl p-6 focus:outline-none ${className}`}
          >
            {children}
          </m.div>
        </m.div>
      )}
    </AnimatePresence>
  );
}
