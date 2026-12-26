import { expect, test } from "@playwright/test";
import { fetchLatestTestEmail } from "./helpers/auth";

test.describe("Phase 8H.5 Active Sessions & Device Management E2E", () => {
  test("Browser A revokes Browser B session -> Browser B redirects to /login with signed-out message while Browser A stays signed in", async ({
    browser,
    page,
  }) => {
    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    const email = `e2e_sessions_${unique}@example.edu`;
    const password = "SessionPassword123!";

    // 1. Signup & verify email in Browser A
    await page.goto("/signup");
    await page.locator("#signup-name").fill("Session Student");
    await page.locator("#signup-email").fill(email);
    await page.locator("#signup-password").fill(password);
    await page.getByRole("button", { name: /create account/i }).click();
    await expect(page).toHaveURL(/\/verify-email/);

    const emailMsg = await fetchLatestTestEmail(page.request, email);
    const otp = emailMsg.text_body.match(/\b(\d{6})\b/)[1];
    await page.locator("#verify-otp-code").fill(otp);
    await page.getByRole("button", { name: /verify & activate account/i }).click();
    await expect(page).toHaveURL(/\/login/);

    // 2. Sign in Browser A and navigate to Profile & Settings
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    await page.goto("/dashboard/settings");
    const sessionsCard = page.getByTestId("devices-sessions-card");
    await expect(sessionsCard).toBeVisible();
    await expect(sessionsCard.getByTestId("current-session-badge")).toBeVisible();

    // 3. Sign in Browser B (independent context)
    const contextB = await browser.newContext();
    const pageB = await contextB.newPage();
    try {
      await pageB.goto("/login");
      await pageB.locator("#login-email").fill(email);
      await pageB.locator("#login-password").fill(password);
      await pageB.getByRole("button", { name: /sign in/i }).click();
      await expect(pageB).toHaveURL(/\/dashboard/);

      // 4. Refresh sessions list in Browser A -> should see 2 sessions
      await sessionsCard.getByRole("button", { name: /refresh active sessions/i }).click();
      const rows = sessionsCard.locator('[data-testid^="session-row-"]');
      await expect(rows).toHaveCount(2);
      await expect(sessionsCard.getByTestId("revoke-other-sessions-btn")).toBeVisible();

      // 5. Revoke Browser B's session from Browser A
      const revokeBtn = sessionsCard.locator('[data-testid^="revoke-session-"]').first();
      await revokeBtn.click();
      await expect(page.getByTestId("session-revoke-modal")).toBeVisible();
      await page.getByTestId("confirm-session-revoke-btn").click();

      await expect(rows).toHaveCount(1);
      await expect(sessionsCard.getByTestId("sessions-notice")).toContainText(/signed out/i);

      // 6. Browser B triggers a protected request -> detects 401 and redirects to /login with message
      await pageB.goto("/dashboard/settings");
      await expect(pageB).toHaveURL(/\/login/);
      await expect(pageB.getByTestId("session-signed-out-banner")).toHaveText(
        "You've been signed out of this session."
      );

      // 7. Browser A remains signed in
      await page.reload();
      await expect(page).toHaveURL(/\/dashboard\/settings/);
      await expect(page.getByTestId("devices-sessions-card")).toBeVisible();
    } finally {
      await contextB.close();
    }
  });
});
