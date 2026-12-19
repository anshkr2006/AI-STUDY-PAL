import { AnimatePresence, motion } from "framer-motion";
import { useEffect } from "react";
import { fadeIn, modalSpring } from "../../lib/motion";

export function GlassModal({
  open,
  onClose,
  title,
  children,
  maxWidth = "max-w-lg",
  className = "",
}) {
  useEffect(() => {
    if (!open) return undefined;
    const handleKey = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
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
          <motion.div
            key="glass-modal-panel"
            variants={modalSpring}
            initial="hidden"
            animate="visible"
            exit="exit"
            onClick={(e) => e.stopPropagation()}
            className={`glass-modal w-full ${maxWidth} max-h-[90vh] overflow-y-auto rounded-3xl p-6 ${className}`}
          >
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
