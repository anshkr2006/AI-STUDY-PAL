import { expect, test } from "@playwright/test";

test("Signup password strength meter updates live without network requests and Login remains unchanged", async ({
  page,
}, testInfo) => {
  const theme = testInfo.project.metadata?.theme || "light";
  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  // Login must NOT render strength meter
  await page.goto("/login");
  await expect(page.locator("#login-password")).toBeVisible();
  await expect(page.getByTestId("password-strength-meter")).toHaveCount(0);

  // Signup live meter with zero password-estimation network calls
  await page.goto("/signup");
  const pwInput = page.locator("#signup-password");
  await expect(page.getByTestId("password-strength-label")).toHaveText("Enter a password");
  await page.waitForLoadState("networkidle");

  const pwRequests = [];
  page.on("request", (req) => {
    if (req.url().includes("/api/")) pwRequests.push(req.url());
  });

  await page.locator("#signup-name").fill("Synthetic Student");
  await page.locator("#signup-email").fill("synthetic@example.edu");

  await pwInput.fill("password");
  await expect(page.getByTestId("password-strength-label")).toHaveText("Very Weak");

  await pwInput.fill("copper-lantern-orbit-seven-42");
  await expect(page.getByTestId("password-strength-label")).toHaveText(/Strong|Very Strong/);

  // Delete back to empty
  await pwInput.fill("");
  await expect(page.getByTestId("password-strength-label")).toHaveText("Enter a password");

  // Zero API calls issued for password strength estimation
  expect(pwRequests).toEqual([]);
});
