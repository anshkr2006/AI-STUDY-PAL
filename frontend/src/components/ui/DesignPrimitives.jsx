import { m } from "framer-motion";

/** Consistent surface card matching the #111827 dark / #FFFFFF light design system. */
export function SurfaceCard({
  children,
  className = "",
  interactive = false,
  ...props
}) {
  return (
    <div
      className={`rounded-2xl border border-border-token/90 bg-[#111827] shadow-sm transition duration-150 ${
        interactive ? "hover:-translate-y-0.5 hover:border-indigo-300 dark:border-indigo-500/40 hover:shadow-md" : ""
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

/** Consistent section header with optional eyebrow and action slot. */
export function SectionHeader({ eyebrow, title, description, action, className = "" }) {
  return (
    <div className={`flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between ${className}`}>
      <div>
        {eyebrow && (
          <p className="text-[11px] font-semibold uppercase tracking-widest text-[#A78BFA]">
            {eyebrow}
          </p>
        )}
        <h2 className="mt-1 font-display text-xl sm:text-2xl font-bold text-[#F8FAFC]">
          {title}
        </h2>
        {description && (
          <p className="mt-1 text-sm text-[#A1A9BC] max-w-2xl">{description}</p>
        )}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

/** Reusable skeleton block for loading states. */
export function SkeletonBlock({ className = "h-24 w-full" }) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded-2xl border border-border-token bg-[#111827]/70 ${className}`}
    />
  );
}

/** Accessible modal shell with subtle 200ms fade/scale entry. */
export function ModalShell({ open, onClose, title, children, maxWidth = "max-w-lg" }) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
      onClick={onClose}
    >
      <m.div
        initial={{ opacity: 0, scale: 0.97, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
        className={`w-full ${maxWidth} rounded-2xl border border-border-token bg-[#111827] p-6 shadow-2xl`}
        onClick={(e) => e.stopPropagation()}
      >
        {children}
      </m.div>
    </div>
  );
}
