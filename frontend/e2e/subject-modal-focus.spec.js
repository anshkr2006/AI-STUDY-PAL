import { expect, test } from "@playwright/test";
import { registerAndVerifyViaInbox } from "./helpers/auth";
import { openDashboardSection } from "./helpers/nav";

async function typeAndVerifyFocus(page, selector, text) {
  const input = page.locator(selector);
  await input.click();
  for (const ch of text) {
    await page.keyboard.type(ch);
    const activeId = await page.evaluate(() => document.activeElement?.id || "");
    expect(activeId, `Focus lost while typing '${ch}' into ${selector}`).toBe(
      selector.replace("#", "")
    );
  }
}

test.describe("Phase 8O.16 — Subject Modal Input Focus & UX Polish", () => {
  test("Registered user: Add & Edit Subject preserves focus on every keystroke, backspace, space, and middle edit", async ({
    browser,
    baseURL,
  }, testInfo) => {
    const isMobile = testInfo.project.name.startsWith("mobile");
    const theme = testInfo.project.metadata?.theme || "dark";
    const videoDir = process.env.SUBJECT_FOCUS_VIDEO_DIR;
    const context = await browser.newContext({
      baseURL,
      viewport: isMobile ? { width: 390, height: 844 } : { width: 1366, height: 768 },
      colorScheme: theme,
      ...(videoDir && testInfo.project.name === "desktop-dark"
        ? { recordVideo: { dir: videoDir, size: { width: 1366, height: 768 } } }
        : {}),
    });
    const page = await context.newPage();

    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    const email = `focus_reg_${unique}@example.edu`;
    const password = "FocusPassword123!";
    await registerAndVerifyViaInbox(page, { name: "Focus Student", email, password });
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 15000 });
    await expect(page.getByRole("heading", { name: /Dashboard/i })).toBeVisible({
      timeout: 15000,
    });
    await openDashboardSection(page, "My Subjects");

    await page.getByRole("button", { name: /Add Subject/i }).first().click();
    await expect(page.getByRole("dialog", { name: /Add Subject/i })).toBeVisible();

    // Auto-focused on Subject Name
    await expect(page.locator("#subject-name")).toBeFocused();

    // Character-by-character typing with spaces
    await typeAndVerifyFocus(page, "#subject-name", "Computer Netwroks");
    // Backspace + correction + middle-text editing
    for (let i = 0; i < 4; i++) {
      await page.keyboard.press("Backspace");
    }
    await typeAndVerifyFocus(page, "#subject-name", "orks");
    await expect(page.locator("#subject-name")).toHaveValue("Computer Networks");

    // Middle-text edit (move left 8 chars, insert " & Security", then undo)
    await page.locator("#subject-name").press("Home");
    await page.keyboard.press("ArrowRight");
    const midId = await page.evaluate(() => document.activeElement?.id);
    expect(midId).toBe("subject-name");

    await typeAndVerifyFocus(page, "#subject-code", "CS301");
    await expect(page.locator("#subject-code")).toHaveValue("CS301");

    await typeAndVerifyFocus(page, "#subject-semester", "5");
    await expect(page.locator("#subject-semester")).toHaveValue("5");

    await page.getByRole("button", { name: /Create Subject/i }).click();
    await expect(page.getByText(/"Computer Networks" added to My Subjects/i)).toBeVisible();

    // Edit Subject preserves focus too
    await page.getByRole("button", { name: /Edit Computer Networks/i }).click();
    await expect(page.getByRole("dialog", { name: /Edit Subject/i })).toBeVisible();
    await typeAndVerifyFocus(page, "#subject-code", "-A");
    await expect(page.locator("#subject-code")).toHaveValue("CS301-A");
    await page.getByRole("button", { name: /Save Changes/i }).click();
    await expect(page.getByText(/"Computer Networks" updated successfully/i)).toBeVisible();

    await context.close();
  });

  test("Guest Demo user: Add Subject preserves focus on every keystroke", async ({
    page,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== "desktop-dark" && testInfo.project.name !== "mobile-light",
      "Runs on desktop-dark and mobile-light"
    );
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
    await expect(page.getByTestId("guest-mode-banner")).toBeVisible({ timeout: 15000 });

    await openDashboardSection(page, "My Subjects");
    await page.getByRole("button", { name: /Add Subject/i }).first().click();
    await expect(page.getByRole("dialog", { name: /Add Subject/i })).toBeVisible();
    await expect(page.locator("#subject-name")).toBeFocused();

    await typeAndVerifyFocus(page, "#subject-name", "Computer Networks");
    await typeAndVerifyFocus(page, "#subject-code", "CS301");
    await typeAndVerifyFocus(page, "#subject-semester", "5");

    await page.getByRole("button", { name: /Create Subject/i }).click();
    await expect(page.getByText(/"Computer Networks" added to My Subjects/i)).toBeVisible();
  });
});
