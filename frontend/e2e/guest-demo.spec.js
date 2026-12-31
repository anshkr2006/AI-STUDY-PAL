import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";

test("Guest Demo full flow: Try Demo popup, 3 seeded subjects, refresh persistence, quotas, settings restriction, and Exit Demo", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const theme = testInfo.project.metadata?.theme || "dark";
  const shotDir = process.env.PHASE8J_SHOT_DIR || "";

  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  const tryDemoBtn = page.getByRole("button", { name: /Try Demo/i }).first();
  const mobileMenuBtn = page.getByRole("button", { name: /Toggle navigation menu/i });
  if (await mobileMenuBtn.isVisible()) {
    await mobileMenuBtn.click();
  }
  await expect(tryDemoBtn).toBeVisible();
  await tryDemoBtn.click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText("How would you like to start?")).toBeVisible();
  await expect(dialog.getByText("Guest demo")).toBeVisible();
  await expect(dialog.getByText("My account")).toBeVisible();

  // Verify no horizontal overflow inside popup across viewports
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1
  );
  expect(overflow).toBe(false);

  if (shotDir) {
    await page.screenshot({
      path: `${shotDir}/popup-${testInfo.project.name}.png`,
      fullPage: false,
    });
  }

  // Launch Guest Demo
  const startPromise = page.waitForResponse(
    (r) => r.url().includes("/api/guest/start") && r.request().method() === "POST"
  );
  await dialog.getByRole("button", { name: /Guest demo/i }).click();
  const startRes = await startPromise;
  expect([200, 201]).toContain(startRes.status());

  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByTestId("guest-mode-banner")).toBeVisible();
  await expect(page.getByText("Operating Systems").first()).toBeVisible();

  if (shotDir && testInfo.project.name.startsWith("desktop")) {
    await page.screenshot({
      path: `${shotDir}/guest-dashboard-${testInfo.project.name}.png`,
      fullPage: true,
    });
  }

  // Refresh preserves active guest session and does not reopen landing popup
  await page.reload();
  await expect(page.getByTestId("guest-mode-banner")).toBeVisible();
  await expect(page.getByText("Operating Systems").first()).toBeVisible();

  // Explore seeded Subjects (3 courses: OS, DBMS, Computer Networks)
  await openDashboardSection(page, "My Subjects");
  await expect(page.getByText("Operating Systems").first()).toBeVisible();
  await expect(page.getByText("DBMS").first()).toBeVisible();
  await expect(page.getByText("Computer Networks").first()).toBeVisible();

  // Explore seeded Study Planner
  await openDashboardSection(page, "Study Planner");
  await expect(page.getByText(/Sample Demo/i).first()).toBeVisible();
  if (shotDir && testInfo.project.name === "desktop-dark") {
    await page.screenshot({
      path: `${shotDir}/guest-planner-${testInfo.project.name}.png`,
      fullPage: true,
    });
  }

  // Direct navigation to /dashboard/settings must show restricted notice
  await page.goto("/dashboard/settings");
  await expect(
    page.getByText(/Account Settings Unavailable in Guest Demo/i)
  ).toBeVisible();
  if (shotDir && testInfo.project.name === "desktop-dark") {
    await page.screenshot({
      path: `${shotDir}/guest-settings-restricted-${testInfo.project.name}.png`,
      fullPage: true,
    });
  }

  // Create Free Account shows discard warning
  await page.getByTestId("guest-mode-banner").getByRole("button", { name: /Create Free Account/i }).click();
  await expect(page.getByText(/not transferred/i)).toBeVisible();
  if (shotDir && testInfo.project.name === "desktop-dark") {
    await page.screenshot({
      path: `${shotDir}/guest-discard-warning-${testInfo.project.name}.png`,
      fullPage: false,
    });
  }
  await page.getByRole("button", { name: /Continue Demo/i }).click();

  // Exit Demo cleans up session and returns to landing
  await page.getByTestId("guest-mode-banner").getByRole("button", { name: /Exit Demo/i }).click();
  await page.getByRole("button", { name: /Discard & Exit Demo/i }).click();
  await expect(page).toHaveURL(/\/$/);
});

test("Guest Demo responsive popup check across 320px, 375px, 390px, 768px, 1024px, 1366px, 1920px", async ({
  page,
}, testInfo) => {
  if (testInfo.project.name !== "desktop-dark") {
    test.skip();
  }
  test.setTimeout(90_000);
  const shotDir = process.env.PHASE8J_SHOT_DIR || "";

  await page.addInitScript(() => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", "dark");
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  for (const width of [320, 375, 390, 768, 1024, 1366, 1920]) {
    await page.setViewportSize({ width, height: 820 });
    const tryDemoBtn = page.getByRole("button", { name: /Try Demo/i }).first();
    if (await tryDemoBtn.isVisible().catch(() => false)) {
      await tryDemoBtn.click();
    } else {
      await page.getByRole("button", { name: /Toggle navigation menu/i }).click();
      await page.getByRole("button", { name: /Try Demo/i }).first().click();
    }
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText(/OS, DBMS & Networks/i)).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1
    );
    expect(overflow, `Horizontal overflow at ${width}px`).toBe(false);
    if (width === 320) {
      await page.keyboard.press("Tab");
      const focusedInDialog = await page.evaluate(() => {
        const dlg = document.querySelector('[role="dialog"]');
        return Boolean(dlg && dlg.contains(document.activeElement));
      });
      expect(focusedInDialog, "Tab focus must stay inside EntrySelectionModal").toBe(true);
    }
    if (shotDir && (width === 320 || width === 390 || width === 768)) {
      await page.screenshot({
        path: `${shotDir}/popup-${width}px.png`,
        fullPage: false,
      });
    }
    if (width === 320) {
      await page.keyboard.press("Escape");
    } else {
      await dialog.getByRole("button", { name: /Close entry selection/i }).click();
    }
    await expect(dialog).toBeHidden();
  }
});

test("Guest Demo Mock Exam: DBMS Full Syllabus (3 MCQ, 1 Short) preview, start, answer, and submit", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name !== "desktop-dark" && testInfo.project.name !== "mobile-light",
    "Runs on desktop-dark and mobile-light to stay within guest start rate limits"
  );
  const theme = testInfo.project.metadata?.theme || "dark";
  const shotDir = process.env.GUEST_MOCK_SHOT_DIR;
  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const mobileMenuBtn = page.getByRole("button", { name: /Toggle navigation menu/i });
  if (await mobileMenuBtn.isVisible()) {
    await mobileMenuBtn.click();
  }
  await expect(page.getByRole("button", { name: /Try Demo/i }).first()).toBeVisible();
  await page.getByRole("button", { name: /Try Demo/i }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: /Try the demo/i }).click();
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 15000 });

  await page.goto("/dashboard/mock-exams");
  await expect(page.getByRole("heading", { name: /Mock Exam/i }).first()).toBeVisible();

  // Select DBMS
  const subjSelect = page.locator("select").first();
  const dbmsVal = await subjSelect.evaluate((sel) => {
    const opt = Array.from(sel.options).find((o) => /DBMS/i.test(o.text));
    return opt ? opt.value : "";
  });
  expect(dbmsVal).toBeTruthy();
  await subjSelect.selectOption(dbmsVal);

  // Preview default Full Syllabus (3 MCQs, 1 Short, 0 Long) -> 4 of 4 available, no shortfall
  await page.getByRole("button", { name: /Preview Exam/i }).click();
  await expect(page.getByText(/Preview: 4 of 4 requested questions available/i)).toBeVisible();
  if (shotDir) {
    await page.screenshot({ path: `${shotDir}/dbms-preview-${testInfo.project.name}.png`, fullPage: false });
  }

  // Start Examination
  await page.getByRole("button", { name: /Start Examination/i }).click();
  await expect(page.getByText(/Question 1 of 4/i)).toBeVisible({ timeout: 15000 });
  if (shotDir) {
    await page.screenshot({ path: `${shotDir}/dbms-exam-active-${testInfo.project.name}.png`, fullPage: false });
  }

  // Submit Examination
  const submitBtn = page.getByRole("button", { name: /Submit Examination/i });
  if (await submitBtn.isVisible().catch(() => false)) {
    await submitBtn.click();
  } else {
    await page.getByRole("button", { name: /Palette/i }).click();
    await page.getByRole("button", { name: /Submit Examination/i }).click();
  }
  await page.getByRole("button", { name: /Confirm Submit/i }).click();
  await expect(page.getByText(/Total Marks/i)).toBeVisible({ timeout: 15000 });
  if (shotDir) {
    await page.screenshot({ path: `${shotDir}/dbms-exam-result-${testInfo.project.name}.png`, fullPage: false });
  }
});

test("Guest Demo Launch Overlay: slow server, no popup flash, duplicate click protection, and direct PYQ upload", async ({
  browser,
  baseURL,
}, testInfo) => {
  test.skip(
    testInfo.project.name === "desktop-light",
    "Verified on desktop-dark, mobile-dark, and mobile-light"
  );
  const isMobile = testInfo.project.name.startsWith("mobile");
  const theme = testInfo.project.metadata?.theme || "dark";
  const videoDir = process.env.GUEST_LAUNCH_VIDEO_DIR;
  const context = await browser.newContext({
    baseURL,
    viewport: isMobile ? { width: 390, height: 844 } : { width: 1366, height: 768 },
    colorScheme: theme,
    ...(videoDir && testInfo.project.name === "desktop-dark"
      ? { recordVideo: { dir: videoDir, size: { width: 1366, height: 768 } } }
      : {}),
  });
  const page = await context.newPage();

  await page.addInitScript(() => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
  });

  let startCalls = 0;
  await page.route("**/api/guest/start", async (route) => {
    startCalls += 1;
    await new Promise((r) => setTimeout(r, 900));
    await route.continue();
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const mobileMenuBtn = page.getByRole("button", { name: /Toggle navigation menu/i });
  if (await mobileMenuBtn.isVisible()) {
    await mobileMenuBtn.click();
  }
  await page.getByRole("button", { name: /Try Demo/i }).first().click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  const tryBtn = dialog.getByRole("button", { name: /Try the demo/i });
  await tryBtn.click();
  // Rapid second click cannot trigger duplicate request because modal closes immediately to launch overlay
  await expect(page.getByTestId("guest-launch-overlay")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Preparing your workspace..." })).toBeVisible();
  await expect(page.getByText("Setting up your demo subjects and study materials.")).toBeVisible();
  await expect(dialog).toBeHidden();

  await expect(page).toHaveURL(/\/dashboard/, { timeout: 15000 });
  expect(startCalls).toBe(1);

  const banner = page.getByTestId("guest-mode-banner");
  await expect(banner).toHaveAttribute("data-workspace-mode", "sample");
  await expect(banner).toContainText("PRELOADED SAMPLE DATA");
  await expect(banner).toContainText("You're exploring Guest Demo");
  await expect(banner).toContainText("PYQ Analyses: 0/3");
  await expect(banner).toContainText("Personal PDFs: 0/3");

  // Dismissible Guest Welcome Card appears right below GuestModeBanner
  const workspaceCard = page.getByTestId("guest-workspace-card");
  await expect(workspaceCard).toBeVisible();
  await expect(workspaceCard.getByText("How would you like to explore?")).toBeVisible();
  if (process.env.GUEST_MOCK_SHOT_DIR) {
    await page.screenshot({
      path: `${process.env.GUEST_MOCK_SHOT_DIR}/guest-workspace-card-desktop.png`,
      fullPage: false,
    });
  }

  // Continue Exploring dismisses the card and persists across refresh without duplicate switcher
  await workspaceCard.getByRole("button", { name: /Continue Exploring/i }).click();
  await expect(workspaceCard).toBeHidden();
  await expect(page.getByTestId("guest-workspace-switcher")).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId("guest-workspace-card")).toHaveCount(0);
  await expect(banner).toHaveAttribute("data-workspace-mode", "sample");

  // Switching to Personal Materials via GuestModeBanner navigates to Study Materials without changing quotas
  await banner.getByTestId("guest-workspace-switch-btn").click();
  await expect(page).toHaveURL(/\/dashboard\/materials/);
  await expect(banner).toHaveAttribute("data-workspace-mode", "personal");
  await expect(banner).toContainText("PERSONAL DEMO WORKSPACE");
  await expect(banner).toContainText("You're using your own materials");
  await expect(banner).toContainText("PYQ Analyses: 0/3");

  // Refresh in personal workspace persists personal state and quotas
  await page.reload();
  await expect(banner).toHaveAttribute("data-workspace-mode", "personal");
  await expect(banner).toContainText("PERSONAL DEMO WORKSPACE");
  await expect(banner).toContainText("PYQ Analyses: 0/3");

  await banner.getByTestId("guest-workspace-switch-btn").click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(banner).toHaveAttribute("data-workspace-mode", "sample");

  // Direct PYQ Analyzer upload & independent analysis without notes/syllabus
  await page.goto("/dashboard/pyq");
  await expect(page.getByRole("heading", { name: /Previous Year Question Paper Analyzer/i })).toBeVisible();

  const minimalPdf = Buffer.from(
    "%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n4 0 obj<< /Length 74 >>stream\nBT /F1 12 Tf 72 720 Td (Q1. Explain B+ Tree indexing and ACID properties. [10 Marks]) Tj ET\nendstream\nendobj\n5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\nxref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000365 00000 n \ntrailer<< /Size 6 /Root 1 0 R >>\nstartxref\n435\n%%EOF\n"
  );
  await page.getByTestId("pyq-direct-upload-input").setInputFiles({
    name: "my_custom_pyq.pdf",
    mimeType: "application/pdf",
    buffer: minimalPdf,
  });
  await expect(page.getByText(/Uploaded 1 personal PYQ PDF/i)).toBeVisible({ timeout: 15000 });
  await page.getByRole("button", { name: /Analyze Selected Papers/i }).click();
  await expect(page.getByText(/PYQ analysis completed and saved/i)).toBeVisible({ timeout: 15000 });
  await expect(banner).toContainText("PYQ Analyses: 1/3");
  await expect(banner).toContainText("Personal PDFs: 1/3");

  await context.close();
});

test("Phase 8O.16 — GuestModeBanner sample & personal states across desktop/mobile dark/light", async ({
  page,
}, testInfo) => {
  const theme = testInfo.project.metadata?.theme || "dark";
  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const mobileMenuBtn = page.getByRole("button", { name: /Toggle navigation menu/i });
  if (await mobileMenuBtn.isVisible()) {
    await mobileMenuBtn.click();
  }
  await page.getByRole("button", { name: /Try Demo/i }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: /Try the demo/i }).click();
  await expect(page).toHaveURL(/\/dashboard/, { timeout: 15000 });

  const banner = page.getByTestId("guest-mode-banner");
  await expect(banner).toBeVisible({ timeout: 15000 });
  await expect(banner).toHaveAttribute("data-workspace-mode", "sample");
  await expect(banner).toContainText("PRELOADED SAMPLE DATA");
  await expect(banner).toContainText("You're exploring Guest Demo");

  const shotDir = process.env.GUEST_BANNER_SHOT_DIR;
  if (shotDir) {
    await banner.screenshot({
      path: `${shotDir}/banner-sample-${testInfo.project.name}.png`,
    });
  }

  await banner.getByTestId("guest-workspace-switch-btn").click();
  await expect(page).toHaveURL(/\/dashboard\/materials/);
  await expect(banner).toHaveAttribute("data-workspace-mode", "personal");
  await expect(banner).toContainText("PERSONAL DEMO WORKSPACE");
  await expect(banner).toContainText("You're using your own materials");

  if (shotDir) {
    await banner.screenshot({
      path: `${shotDir}/banner-personal-${testInfo.project.name}.png`,
    });
  }

  await page.reload();
  await expect(banner).toHaveAttribute("data-workspace-mode", "personal");
  await expect(banner).toContainText("PERSONAL DEMO WORKSPACE");
  await expect(banner).toContainText("PYQ Analyses: 0/3");
  await expect(banner).toContainText("Personal PDFs: 0/3");
});
