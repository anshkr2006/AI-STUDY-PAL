import { Badge, GlassButton, GlassCard } from "../ui";
import { NavIcon } from "./NavIcon";

export function ComingSoonPanel({ item, onReturnToOverview }) {
  return (
    <GlassCard elevated className="rounded-3xl p-8 sm:p-10 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent">
        <NavIcon id={item.id} className="h-6 w-6" />
      </div>

      <div className="mt-4 flex items-center justify-center gap-2">
        <h2 className="font-display text-xl font-bold text-text-primary">{item.label}</h2>
        <Badge tone="accent">Coming Soon</Badge>
      </div>

      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-text-muted">
        {item.description}
      </p>

      <div className="mt-6">
        <GlassButton variant="secondary" onClick={onReturnToOverview}>
          Back to Overview
        </GlassButton>
      </div>
    </GlassCard>
  );
}
