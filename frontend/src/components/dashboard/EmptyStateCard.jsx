export function EmptyStateCard({
  title,
  description,
  badge,
  icon,
}) {
  return (
    <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-6 text-center">
      {icon && (
        <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg border border-slate-800 bg-slate-900 text-indigo-400">
          {icon}
        </div>
      )}

      <div className="flex items-center justify-center gap-2">
        <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
        {badge && (
          <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-indigo-300">
            {badge}
          </span>
        )}
      </div>

      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-400">
        {description}
      </p>
    </div>
  );
}
