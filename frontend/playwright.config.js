import { defineConfig, devices } from "@playwright/test";

const python = process.env.E2E_PYTHON || "python";
const executablePath = process.env.E2E_BROWSER_PATH;

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 12_000 },
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5188",
    actionTimeout: 12_000,
    reducedMotion: "reduce",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    launchOptions: executablePath ? { executablePath } : {},
  },
  projects: ["desktop", "mobile"].flatMap((device) =>
    ["dark", "light"].map((theme) => ({
      name: `${device}-${theme}`,
      use: {
        ...(device === "desktop" ? devices["Desktop Chrome"] : devices["Pixel 7"]),
        browserName: "chromium",
        colorScheme: theme,
      },
      metadata: { theme },
    }))
  ),
  webServer: {
    command: `"${python}" ../backend/tests/e2e_server.py`,
    url: "http://127.0.0.1:5188/api/health",
    timeout: 120_000,
    reuseExistingServer: false,
  },
});
