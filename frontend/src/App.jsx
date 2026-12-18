import { useCallback, useEffect, useState } from "react";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

function App() {
  const [status, setStatus] = useState("checking");
  const [healthData, setHealthData] = useState(null);
  const [error, setError] = useState("");

  const checkHealth = useCallback(async () => {
    setStatus("checking");
    setError("");

    try {
      const response = await fetch(`${API_BASE_URL}/api/health`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      setHealthData(data);
      setStatus(data.status === "ok" ? "connected" : "error");
    } catch (err) {
      setHealthData(null);
      setStatus("error");
      setError(err instanceof Error ? err.message : "Unable to reach backend");
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const badgeStyles = {
    checking: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    connected: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    error: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  };

  const statusLabels = {
    checking: "Checking Backend...",
    connected: "Backend Connected",
    error: "Backend Disconnected",
  };

  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <section className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/80 p-6 shadow-xl">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-indigo-400">
              Phase 1 Setup
            </p>
            <h1 className="mt-1 text-2xl font-semibold text-white">
              AI Study Pal V2
            </h1>
          </div>
          <span
            className={`rounded-full border px-3 py-1 text-xs font-medium ${badgeStyles[status]}`}
          >
            {statusLabels[status]}
          </span>
        </div>

        <p className="mt-3 text-sm text-slate-400">
          Adaptive academic intelligence platform for university students.
        </p>

        <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-sm">
          <div className="flex justify-between py-1">
            <span className="text-slate-400">API Endpoint</span>
            <code className="text-slate-200">{API_BASE_URL}/api/health</code>
          </div>

          {healthData && (
            <>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Service</span>
                <span className="text-slate-200">{healthData.service}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Environment</span>
                <span className="text-slate-200">{healthData.environment}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Timestamp</span>
                <span className="text-slate-200 truncate max-w-[210px]">
                  {healthData.timestamp}
                </span>
              </div>
            </>
          )}

          {error && (
            <p className="mt-2 text-xs text-rose-400">Error: {error}</p>
          )}
        </div>

        <button
          type="button"
          onClick={checkHealth}
          className="mt-5 w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-indigo-500 cursor-pointer"
        >
          Recheck Connection
        </button>
      </section>
    </main>
  );
}

export default App;
