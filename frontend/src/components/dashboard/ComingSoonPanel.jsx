import { NavIcon } from "./NavIcon";

export function ComingSoonPanel({ item, onReturnToOverview }) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-8 sm:p-10 shadow-xl">
      <div className="max-w-lg">
        <div className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-300">
          <span>Coming Soon</span>
        </div>

        <div className="mt-5 flex items-center gap-3.5">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-800 bg-slate-950 text-indigo-400">
            <NavIcon id={item.id} className="h-5 w-5" />
          </div>
          <h2 className="text-xl font-semibold text-white">{item.label}</h2>
        </div>

        <p className="mt-3 text-sm leading-relaxed text-slate-400">
          {item.description} This module is scheduled for an upcoming release
          and is not yet active.
        </p>

        <button
          type="button"
          onClick={onReturnToOverview}
          className="mt-6 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2 text-sm font-medium text-slate-200 hover:border-indigo-500/50 hover:text-white transition cursor-pointer"
        >
          Back to Overview
        </button>
      </div>
    </section>
  );
}
