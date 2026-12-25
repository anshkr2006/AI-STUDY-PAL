import { expect, test } from "@playwright/test";
import { fetchLatestTestEmail } from "./helpers/auth";

test.describe("Phase 8H Secure Email OTP & Password Recovery Flows", () => {
  test("Signup -> OTP verification (invalid feedback) -> Login -> Forgot Password -> Reset Password -> Old password rejected, New password accepted, Reused link rejected", async ({
    page,
  }) => {
    const unique = `${Date.now()}_${Math.floor(Math.random() * 10000)}`;
    const email = `e2e_auth_${unique}@example.edu`;
    const initialPassword = "InitialPassword123!";
    const newPassword = "UpdatedStrongPassword99!";

    // 1. Signup
    await page.goto("/signup");
    await page.locator("#signup-name").fill("Auth Test Student");
    await page.locator("#signup-email").fill(email);
    await page.locator("#signup-password").fill(initialPassword);
    await page.getByRole("button", { name: /create account/i }).click();

    await expect(page).toHaveURL(/\/verify-email/);
    await expect(page.getByTestId("resend-otp-button")).toBeDisabled();

    // 2. Incorrect OTP feedback
    await page.locator("#verify-otp-code").fill("000000");
    const emailMsg = await fetchLatestTestEmail(page.request, email);
    const otp = emailMsg.text_body.match(/\b(\d{6})\b/)[1];
    if (otp === "000000") {
      await page.locator("#verify-otp-code").fill("111111");
    }
    await page.getByRole("button", { name: /verify & activate account/i }).click();
    await expect(page.getByTestId("verify-otp-error")).toBeVisible();

    // 3. Correct OTP activates account and navigates to Login
    await page.locator("#verify-otp-code").fill(otp);
    await page.getByRole("button", { name: /verify & activate account/i }).click();
    await expect(page).toHaveURL(/\/login/);

    // 4. Login -> Dashboard
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(initialPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    // Logout so we can test Forgot Password from Login (works on both desktop and mobile)
    await page.evaluate(async () => {
      const csrf = (await (await fetch("/api/auth/csrf-token", { credentials: "include" })).json()).csrf_token;
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRFToken": csrf },
      });
    });
    await page.goto("/login");

    // 5. Forgot Password
    await page.getByRole("link", { name: /forgot password\?/i }).click();
    await expect(page).toHaveURL(/\/forgot-password/);
    await page.locator("#forgot-email").fill(email);
    await page.getByRole("button", { name: /send reset link/i }).click();
    await expect(page.getByTestId("forgot-password-confirmation")).toBeVisible();

    // 6. Open reset link from isolated test inbox
    const resetMsg = await fetchLatestTestEmail(page.request, email);
    const linkMatch = resetMsg.text_body.match(/https?:\/\/[^\s]+\/reset-password#token=[^\s]+/);
    expect(linkMatch).not.toBeNull();
    const resetPath = new URL(linkMatch[0]).pathname + new URL(linkMatch[0]).hash;

    await page.goto(resetPath);
    await expect(page.locator("#reset-password")).toBeVisible();

    // Verify eyes close on password focus (visible on desktop AuthLayout panel) and match indicator works
    await page.locator("#reset-password").focus();
    const eyes = page.getByTestId("eye-follow").first();
    if (await eyes.isVisible()) {
      await expect(eyes).toHaveAttribute("data-eyes-closed", "true");
    }
    await page.locator("#reset-password").fill(newPassword);

    await page.locator("#reset-confirm-password").focus();
    if (await eyes.isVisible()) {
      await expect(eyes).toHaveAttribute("data-eyes-closed", "true");
    }
    await page.locator("#reset-confirm-password").fill(newPassword);
    await expect(page.getByTestId("password-match-indicator")).toContainText("Passwords match");

    await page.getByRole("button", { name: /update password/i }).click();
    await expect(page).toHaveURL(/\/login/);

    // 7. Old password rejected, new password accepted
    await page.locator("#login-email").fill(email);
    await page.locator("#login-password").fill(initialPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page.getByRole("alert")).toContainText(/invalid email or password/i);

    await page.locator("#login-password").fill(newPassword);
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    // 8. Reused reset link is rejected
    await page.goto(resetPath);
    await expect(page.getByTestId("reset-link-invalid")).toBeVisible();
  });
});
