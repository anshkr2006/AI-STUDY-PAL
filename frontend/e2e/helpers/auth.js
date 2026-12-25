import { expect } from "@playwright/test";

/**
 * Fetch the latest email from the isolated E2E test inbox for a recipient.
 */
export async function fetchLatestTestEmail(request, email) {
  const res = await request.get(`/api/test/inbox?email=${encodeURIComponent(email)}`);
  expect(res.ok()).toBeTruthy();
  const data = await res.json();
  const messages = data.messages || [];
  expect(messages.length).toBeGreaterThan(0);
  return messages[messages.length - 1];
}

/**
 * Register a synthetic user via /signup, retrieve the 6-digit OTP from the
 * isolated test inbox, verify through /verify-email, and land on /login.
 */
export async function registerAndVerifyViaInbox(page, { name, email, password }) {
  await page.goto("/signup");
  await page.locator("#signup-name").fill(name);
  await page.locator("#signup-email").fill(email);
  await page.locator("#signup-password").fill(password);
  await page.getByRole("button", { name: /create account/i }).click();

  await expect(page).toHaveURL(/\/verify-email/);

  const emailMsg = await fetchLatestTestEmail(page.request, email);
  const otpMatch = emailMsg.text_body.match(/\b(\d{6})\b/);
  expect(otpMatch).not.toBeNull();

  await page.locator("#verify-otp-code").fill(otpMatch[1]);
  await page.getByRole("button", { name: /verify & activate account/i }).click();

  await expect(page).toHaveURL(/\/login/);
}
