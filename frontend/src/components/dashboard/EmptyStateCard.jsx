import { Badge } from "../ui";

export function EmptyStateCard({ title, description, badge, icon }) {
  return (
    <div className="rounded-2xl border border-dashed border-border-token bg-[var(--glass-bg-subtle)] p-6 text-center">
      {icon && (
        <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl border border-accent/20 bg-accent-soft text-accent">
          {icon}
        </div>
      )}

      <div className="flex items-center justify-center gap-2">
        <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
        {badge && <Badge tone="accent">{badge}</Badge>}
      </div>

      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-text-muted">
        {description}
      </p>
    </div>
  );
}
