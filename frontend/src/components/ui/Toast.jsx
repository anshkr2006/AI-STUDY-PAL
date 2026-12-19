import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, AlertCircle, X } from "lucide-react";
import { useEffect } from "react";
import { APPLE_SPRING } from "../../lib/motion";

export function Toast({ message, type = "success", onDismiss, duration = 4000 }) {
  useEffect(() => {
    if (!message || !onDismiss) return undefined;
    const timer = window.setTimeout(onDismiss, duration);
    return () => window.clearTimeout(timer);
  }, [message, onDismiss, duration]);

  return (
    <AnimatePresence>
      {message && (
        <motion.div
          role={type === "error" ? "alert" : "status"}
          initial={{ opacity: 0, y: 18, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 10, scale: 0.96 }}
          transition={APPLE_SPRING}
          className={`glass-surface-elevated relative overflow-hidden flex items-center gap-3 rounded-2xl px-4 py-3 text-sm ${
            type === "error"
              ? "border-rose-500/40 text-rose-400"
              : "border-emerald-500/40 text-emerald-400"
          }`}
        >
          {type === "error" ? (
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          )}
          <span className="flex-1 text-text-primary">{message}</span>
          {onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              aria-label="Dismiss notification"
              className="rounded-lg p-1 text-text-muted hover:text-text-primary cursor-pointer"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
          <motion.div
            aria-hidden="true"
            initial={{ scaleX: 1 }}
            animate={{ scaleX: 0 }}
            transition={{ duration: duration / 1000, ease: "linear" }}
            className={`absolute bottom-0 left-0 right-0 h-0.5 origin-left ${
              type === "error" ? "bg-rose-500" : "bg-emerald-500"
            }`}
          />
        </motion.div>
      )}
    </AnimatePresence>
  );
}
