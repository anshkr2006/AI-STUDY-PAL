import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import lighthouse from "lighthouse";
import { launch } from "chrome-launcher";
import { request } from "@playwright/test";

const base = "http://127.0.0.1:5189";
const portCheck = await fetch(base + "/api/health").catch(() => null);
if (portCheck) throw new Error("Performance port already in use.");
const env = { ...process.env, STUDY_PAL_E2E_PORT: "5189" };
delete env.STUDY_PAL_E2E_POSTGRES_URL;
const server = spawn(process.env.E2E_PYTHON || "python", ["../backend/tests/e2e_server.py"], {
  env, stdio: ["ignore", "ignore", "ignore"], windowsHide: true,
});
try {
  for (let attempt = 0; ; attempt++) {
    if (server.exitCode !== null || attempt >= 100) throw new Error("Isolated performance server did not start");
    try {
      const response = await fetch(base + "/api/health");
      if (response.ok) break;
    } catch { /* Waiting for isolated server. */ }
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  const api = await request.newContext({ baseURL: base });
  const csrf = async () => (await (await api.get("/api/auth/csrf-token")).json()).csrf_token;
  const email = `lighthouse-${randomUUID()}@example.test`;
  const password = "Password123!";
  const account = await api.post("/api/auth/register", {
    data: { name: "Performance Student", email, password },
    headers: { "X-CSRFToken": await csrf() },
  });
  if (!account.ok()) throw new Error("Performance account creation failed");
  const login = await api.post("/api/auth/login", { data: { email, password },
    headers: { "X-CSRFToken": await csrf() } });
  if (!login.ok()) throw new Error("Performance login failed");
  const cookies = (await api.storageState()).cookies.map(c => `${c.name}=${c.value}`).join("; ");
  await api.dispose();

  await mkdir("lighthouse-results", { recursive: true });
  for (const [name, path] of [["landing", "/"], ["login", "/login"], ["dashboard", "/dashboard"]]) {
    if (process.env.LIGHTHOUSE_PAGE && process.env.LIGHTHOUSE_PAGE !== name) continue;
    const chrome = await launch({
      chromePath: process.env.E2E_BROWSER_PATH,
      chromeFlags: ["--headless=new", "--disable-extensions", "--no-first-run"],
      logLevel: "silent",
    });
    try {
      const result = await lighthouse(base + path, {
        port: chrome.port, logLevel: "error", output: "json", onlyCategories: ["performance", "accessibility"],
        ...(name === "dashboard" ? { extraHeaders: { Cookie: cookies } } : {}),
      });
      const { lhr } = result;
      if (lhr.runtimeError || new URL(lhr.finalDisplayedUrl).pathname !== path) {
        throw new Error(`Invalid Lighthouse navigation for ${name}: ${lhr.finalDisplayedUrl}`);
      }
      const scores = Object.fromEntries(Object.entries(lhr.categories).map(([key, value]) => [key, Math.round(value.score * 100)]));
      // Persist a compact, credential-free summary and failing audit IDs.
      const breakdown = lhr.audits["lcp-breakdown-insight"]?.details?.items;
      if (process.env.LIGHTHOUSE_DIAGNOSTICS) console.log("LCP breakdown", JSON.stringify(breakdown));
      const lcp = lhr.audits["largest-contentful-paint"]?.displayValue;
      const failedAudits = Object.entries(lhr.audits).filter(([, audit]) =>
        audit.score !== null && audit.score < 0.9).map(([id, audit]) => ({
        id, score: audit.score, displayValue: audit.displayValue,
      }));
      await writeFile(`lighthouse-results/${name}.json`, JSON.stringify({ scores, lcp, failedAudits }, null, 2));
      console.log(name, JSON.stringify(scores), "LCP", lcp, JSON.stringify(failedAudits));
    } finally {
      await chrome.kill();
    }
  }
} finally {
  server.kill();
}
