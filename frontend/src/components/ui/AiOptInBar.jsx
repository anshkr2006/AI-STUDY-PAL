import { ShieldCheck, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { getMentorStatus } from "../../api/mentor";

export function AiOptInBar({
  enabled,
  onToggle,
  label = "Use Gemini (send relevant excerpts)",
}) {
  const [status, setStatus] = useState(null);

  useEffect(() => {
    let active = true;
    getMentorStatus()
      .then((res) => {
        if (active) setStatus(res);
      })
      .catch(() => {
        if (active) setStatus(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const canUseGemini = Boolean(
    status?.gemini_available && status?.saved_external_ai_consent
  );
  const quota = status?.quota;

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs text-text-muted">
      <label className="inline-flex items-center gap-2 cursor-pointer select-none">
        <input
          type="checkbox"
          checked={Boolean(enabled && canUseGemini)}
          disabled={!canUseGemini}
          onChange={(e) => onToggle(e.target.checked)}
          className="rounded border-border-token accent-accent"
        />
        <ShieldCheck className="h-3.5 w-3.5 text-accent shrink-0" aria-hidden="true" />
        <span>
          {canUseGemini
            ? label
            : "External AI consent off in Settings — using offline mode"}
        </span>
      </label>

      <div className="flex items-center gap-2">
        <span
          className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
            enabled && canUseGemini
              ? "border-accent/40 bg-accent-soft text-accent"
              : "border-amber-500/40 bg-amber-500/10 text-amber-500 dark:text-amber-300"
          }`}
        >
          <Sparkles className="h-3 w-3" aria-hidden="true" />
          {enabled && canUseGemini ? "Gemini" : "Offline Local"}
        </span>
        {quota && (
          <span
            title={`Shared daily limit resets at ${quota.reset_at_utc}`}
            className="rounded-full border border-border-token px-2 py-0.5 text-[11px] text-text-muted"
          >
            {quota.remaining_today}/{quota.daily_limit} left
          </span>
        )}
      </div>
    </div>
  );
}
