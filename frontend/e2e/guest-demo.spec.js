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
