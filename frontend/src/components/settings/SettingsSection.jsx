import { Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import {
  GlassButton,
  GlassCard,
  GlassCheckbox,
  GlassInput,
  GlassSelect,
} from "../ui";

export function SettingsSection() {
  const { user, updatePreferences } = useAuth();
  const { theme, setTheme } = useTheme();
  const [dailyHoursPref, setDailyHoursPref] = useState(
    String(user?.preferences?.default_daily_hours ?? 3)
  );
  const [difficultyPref, setDifficultyPref] = useState(
    user?.preferences?.default_quiz_difficulty || "medium"
  );
  const [externalAiConsent, setExternalAiConsent] = useState(
    Boolean(user?.preferences?.external_ai_consent)
  );
  const [isSaving, setIsSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (user?.preferences) {
      setDailyHoursPref(String(user.preferences.default_daily_hours ?? 3));
      setDifficultyPref(user.preferences.default_quiz_difficulty || "medium");
      setExternalAiConsent(Boolean(user.preferences.external_ai_consent));
    }
  }, [user]);

  const handleSavePrefs = async (e) => {
    e.preventDefault();
    setError("");
    setSavedNotice("");
    setIsSaving(true);
    try {
      await updatePreferences({
        default_daily_hours: Number(dailyHoursPref),
        default_quiz_difficulty: difficultyPref,
        external_ai_consent: externalAiConsent,
      });
      setSavedNotice("Study preferences saved to your account.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <GlassCard elevated className="rounded-3xl p-6 space-y-4">
        <h2 className="font-display text-xl font-bold text-text-primary">
          Profile &amp; Settings
        </h2>
        <p className="text-sm text-text-muted">
          Manage your student profile, appearance theme, and persisted study preferences.
        </p>

        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-3 pt-2">
          <div className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
            <dt className="text-xs text-text-muted">Name</dt>
            <dd className="mt-1 text-sm font-semibold text-text-primary">{user?.name}</dd>
          </div>
          <div className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
            <dt className="text-xs text-text-muted">Email</dt>
            <dd className="mt-1 text-sm font-semibold text-text-primary truncate">
              {user?.email}
            </dd>
          </div>
          <div className="rounded-2xl border border-border-token bg-[var(--glass-bg-subtle)] p-4">
            <dt className="text-xs text-text-muted">Member Since</dt>
            <dd className="mt-1 text-sm font-semibold text-text-primary">
              {user?.created_at
                ? new Date(user.created_at).toLocaleDateString()
                : "—"}
            </dd>
          </div>
        </dl>
      </GlassCard>

      <GlassCard className="p-6 space-y-4">
        <h3 className="font-display text-base font-bold text-text-primary">Appearance</h3>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            aria-pressed={theme === "dark"}
            onClick={() => setTheme("dark")}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium transition cursor-pointer ${
              theme === "dark"
                ? "border-accent bg-accent text-white shadow-[0_6px_18px_-6px_var(--accent-glow)]"
                : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted hover:text-text-primary"
            }`}
          >
            <Sun className="h-4 w-4" aria-hidden="true" />
            <span>Dark Theme (Default)</span>
          </button>
          <button
            type="button"
            aria-pressed={theme === "light"}
            onClick={() => setTheme("light")}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium transition cursor-pointer ${
              theme === "light"
                ? "border-accent bg-accent text-white shadow-[0_6px_18px_-6px_var(--accent-glow)]"
                : "border-border-token bg-[var(--glass-bg-subtle)] text-text-muted hover:text-text-primary"
            }`}
          >
            <Moon className="h-4 w-4" aria-hidden="true" />
            <span>Light Theme</span>
          </button>
        </div>
      </GlassCard>

      <GlassCard className="p-6 space-y-4">
        <h3 className="font-display text-base font-bold text-text-primary">
          Study Preferences
        </h3>
        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-400"
          >
            {error}
          </div>
        )}
        {savedNotice && (
          <div
            role="status"
            className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-500"
          >
            {savedNotice}
          </div>
        )}
        <form onSubmit={handleSavePrefs} className="space-y-4 max-w-md">
          <div>
            <label htmlFor="pref-hours" className="block text-xs font-medium text-text-primary mb-1.5">
              Default Daily Study Hours
            </label>
            <GlassInput
              id="pref-hours"
              type="number"
              min="0.5"
              max="16"
              step="0.5"
              value={dailyHoursPref}
              onChange={(e) => setDailyHoursPref(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="pref-diff" className="block text-xs font-medium text-text-primary mb-1.5">
              Default Practice Difficulty
            </label>
            <GlassSelect
              id="pref-diff"
              value={difficultyPref}
              onChange={(e) => setDifficultyPref(e.target.value)}
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </GlassSelect>
          </div>

          <GlassCheckbox
            id="pref-ai-consent"
            checked={externalAiConsent}
            onChange={(e) => setExternalAiConsent(e.target.checked)}
            label="I explicitly consent to sending selected study excerpts to an external AI provider when configured (local NLP fallback is always used by default)."
          />

          <GlassButton type="submit" variant="primary" disabled={isSaving}>
            {isSaving ? "Saving..." : "Save Preferences"}
          </GlassButton>
        </form>
      </GlassCard>
    </div>
  );
}
