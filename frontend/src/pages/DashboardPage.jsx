import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function DashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
      navigate("/login", { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  const formattedDate = user?.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
      })
    : "—";

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/80 bg-slate-900/60 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                <path d="M6 12v5c3 3 9 3 12 0v-5" />
              </svg>
            </div>
            <div>
              <span className="font-semibold text-white">AI Study Pal V2</span>
              <span className="ml-2 rounded bg-emerald-500/15 px-2 py-0.5 text-xs font-medium text-emerald-300 border border-emerald-500/30">
                Authenticated
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            disabled={isLoggingOut}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-1.5 text-sm font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800 disabled:opacity-60 cursor-pointer"
          >
            {isLoggingOut ? "Signing out..." : "Sign out"}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 sm:p-8 shadow-xl">
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
            Student Workspace
          </p>
          <h1 className="mt-2 text-2xl font-semibold text-white">
            Welcome, {user?.name}
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            Your session is active and secured via an HttpOnly cookie. Full
            study modules will be added in upcoming phases.
          </p>

          <dl className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <dt className="text-xs text-slate-400">Student Name</dt>
              <dd className="mt-1 text-sm font-medium text-slate-100">
                {user?.name}
              </dd>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <dt className="text-xs text-slate-400">Email</dt>
              <dd className="mt-1 text-sm font-medium text-slate-100 truncate">
                {user?.email}
              </dd>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <dt className="text-xs text-slate-400">Member Since</dt>
              <dd className="mt-1 text-sm font-medium text-slate-100">
                {formattedDate}
              </dd>
            </div>
          </dl>
        </section>
      </main>
    </div>
  );
}
