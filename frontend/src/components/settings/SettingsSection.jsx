import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";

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
      <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 shadow-xl space-y-4">
        <h2 className="text-xl font-semibold text-white">Profile &amp; Settings</h2>
        <p className="text-sm text-slate-400">
          Manage your student profile, appearance theme, and persisted study
          preferences.
        </p>

        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-3 pt-2">
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
            <dt className="text-xs text-slate-400">Name</dt>
            <dd className="mt-1 text-sm font-medium text-white">{user?.name}</dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
            <dt className="text-xs text-slate-400">Email</dt>
            <dd className="mt-1 text-sm font-medium text-white truncate">
              {user?.email}
            </dd>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
            <dt className="text-xs text-slate-400">Member Since</dt>
            <dd className="mt-1 text-sm font-medium text-white">
              {user?.created_at
                ? new Date(user.created_at).toLocaleDateString()
                : "—"}
            </dd>
          </div>
        </dl>
      </section>

      <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 shadow-xl space-y-4">
        <h3 className="text-base font-semibold text-white">Appearance</h3>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => setTheme("dark")}
            className={`rounded-lg border px-4 py-2 text-sm font-medium transition cursor-pointer ${
              theme === "dark"
                ? "border-indigo-500 bg-indigo-500/20 text-white"
                : "border-slate-700 bg-slate-950 text-slate-300"
            }`}
          >
            Dark Theme (Default)
          </button>
          <button
            type="button"
            onClick={() => setTheme("light")}
            className={`rounded-lg border px-4 py-2 text-sm font-medium transition cursor-pointer ${
              theme === "light"
                ? "border-indigo-500 bg-indigo-500/20 text-white"
                : "border-slate-700 bg-slate-950 text-slate-300"
            }`}
          >
            Light Theme
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 shadow-xl space-y-4">
        <h3 className="text-base font-semibold text-white">Study Preferences</h3>
        {error && (
          <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300">
            {error}
          </div>
        )}
        {savedNotice && (
          <div role="status" className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300">
            {savedNotice}
          </div>
        )}
        <form onSubmit={handleSavePrefs} className="space-y-4 max-w-md">
          <div>
            <label htmlFor="pref-hours" className="block text-xs font-medium text-slate-300 mb-1">
              Default Daily Study Hours
            </label>
            <input
              id="pref-hours"
              type="number"
              min="0.5"
              max="16"
              step="0.5"
              value={dailyHoursPref}
              onChange={(e) => setDailyHoursPref(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="pref-diff" className="block text-xs font-medium text-slate-300 mb-1">
              Default Practice Difficulty
            </label>
            <select
              id="pref-diff"
              value={difficultyPref}
              onChange={(e) => setDifficultyPref(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <label className="flex items-start gap-2.5 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={externalAiConsent}
              onChange={(e) => setExternalAiConsent(e.target.checked)}
              className="mt-0.5 accent-indigo-500"
            />
            <span>
              I explicitly consent to sending selected study excerpts to an
              external AI provider when configured (local NLP fallback is always
              used by default).
            </span>
          </label>
          <button
            type="submit"
            disabled={isSaving}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer"
          >
            {isSaving ? "Saving..." : "Save Preferences"}
          </button>
        </form>
      </section>
    </div>
  );
}
