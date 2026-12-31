import { expect, test } from "@playwright/test";
import { fetchLatestTestEmail } from "./helpers/auth";

test.describe("Phase 8H.6 Account Deletion, Data Export & Privacy E2E", () => {
  test("Public /privacy & /terms -> toggle AI consent -> export data -> delete account -> cannot sign back in", async ({
    page,
  }, testInfo) => {
    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    const email = `e2e_privacy_${unique}@example.edu`;
    const password = "PrivacyPassword123!";

    // 1. Public legal pages (links, dates, zero placeholders)
    const shotDir = process.env.LEGAL_SCREENSHOT_DIR;
    await page.goto("/privacy");
    await expect(page.getByRole("heading", { name: /privacy policy/i })).toBeVisible();
    await expect(page.getByText(/last updated: december 31, 2026/i)).toBeVisible();
    await expect(page.getByRole("link", { name: /aistudypal\.support@gmail\.com/i })).toHaveAttribute(
      "href",
      "mailto:aistudypal.support@gmail.com"
    );
    await expect(page.getByText(/draft|owner review|pending owner/i)).toHaveCount(0);
    if (shotDir) {
      await page.screenshot({ path: `${shotDir}/privacy-${testInfo.project.name}.png`, fullPage: true });
    }

    await page.goto("/terms");
    await expect(page.getByRole("heading", { name: /terms of use/i })).toBeVisible();
    await expect(page.getByText(/last updated: december 31, 2026/i)).toBeVisible();
    await expect(page.getByRole("link", { name: /aistudypal\.support@gmail\.com/i })).toHaveAttribute(
      "href",
      "mailto:aistudypal.support@gmail.com"
    );
    await expect(page.getByText(/draft|owner review|pending owner/i)).toHaveCount(0);
    if (shotDir) {
      await page.screenshot({ path: `${shotDir}/terms-${testInfo.project.name}.png`, fullPage: true });
    }

    // 2. Signup & verify email
    await page.goto("/signup");
    await page.locator("#signup-name").fill("Privacy Student");
    await page.locator("#signup-email").fill(email);
    await page.locator("#signup-password").fill(password);
    await page.getByRole("button", { name: /create account/i }).click();
    await expect(page).toHaveURL(/\/verify-email/);

    const emailMsg = await fetchLatestTestEmail(page.request, email);
    const otp = emailMsg.text_body.match(/\b(\d{6})\b/)[1];
    await page.locator("#verify-otp-code").fill(otp);
    await page.getByRole("button", { name: /verify & activate account/i }).click();
    await expect(page).toHaveURL(/\/login/);

    // 3. Sign in -> Settings -> Data & Privacy
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    await page.goto("/dashboard/settings");
    const privacyCard = page.getByTestId("data-privacy-card");
    await expect(privacyCard).toBeVisible();

    // Toggle external AI consent
    await page.getByText(/allow sending selected study excerpts/i).click();
    await expect(page.getByTestId("privacy-consent-notice")).toBeVisible();

    // Download My Data modal
    await page.getByTestId("open-export-data-btn").click();
    await expect(page.getByTestId("export-data-modal")).toBeVisible();
    await page.locator("#export-verify-password").fill(password);
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.getByTestId("confirm-export-data-btn").click(),
    ]);
    expect(download.suggestedFilename()).toMatch(/^ai-study-pal-export-\d{8}\.zip$/);
    await expect(page.getByTestId("export-success-notice")).toBeVisible();

    // 4. Danger Zone -> Delete Account
    await page.getByTestId("open-delete-account-btn").click();
    await expect(page.getByTestId("delete-account-modal")).toBeVisible();
    await expect(page.getByTestId("deletion-summary-counts")).toBeVisible();
    await page.getByTestId("delete-step-continue-btn").click();

    await page.locator("#delete-verify-password").fill(password);
    await page.getByText(/i understand this permanently deletes/i).click();
    await page.getByTestId("delete-confirm-input").fill("DELETE");
    await page.getByTestId("confirm-delete-account-btn").click();

    // Redirected to /login with deletion confirmation
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByTestId("session-signed-out-banner")).toContainText(
      /your ai study pal account has been deleted/i
    );

    // Deleted account can no longer sign in
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page.getByRole("alert")).toBeVisible();
  });
});
