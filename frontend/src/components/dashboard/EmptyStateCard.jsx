import { motion, useReducedMotion } from "framer-motion";
import { Badge, GlassButton } from "../ui";

export function EmptyStateCard({
  title,
  description,
  badge,
  icon,
  actionLabel,
  onAction,
}) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <div className="rounded-2xl border border-dashed border-accent/30 bg-accent-soft/45 p-6 text-center">
      {icon && (
        <motion.div
          animate={shouldReduceMotion ? undefined : { y: [0, -6, 0] }}
          transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
          className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent"
        >
          {icon}
        </motion.div>
      )}

      <div className="flex items-center justify-center gap-2">
        <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
        {badge && <Badge tone="accent">{badge}</Badge>}
      </div>

      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-text-muted">
        {description}
      </p>

      {actionLabel && onAction && (
        <div className="mt-4">
          <GlassButton variant="primary" size="sm" onClick={onAction}>
            {actionLabel}
          </GlassButton>
        </div>
      )}
    </div>
  );
}
