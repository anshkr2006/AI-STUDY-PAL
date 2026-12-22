import { expect, test } from "@playwright/test";

test("Corner Swing dashboard transitions, exclusions, stationary shell, and rapid navigation", async ({
  page,
}) => {
  const unique = `cs_${Date.now()}_${Math.floor(Math.random() * 10000)}`;
  await page.goto("/signup");
  await page.getByLabel(/Full Name/i).fill("Corner Swing Student");
  await page.getByLabel(/Email/i).fill(`${unique}@test.edu`);
  await page.getByLabel(/^Password$/i).fill("StrongPass123!");
  await page.getByRole("button", { name: /Create Account|Sign Up/i }).click();
  await page.waitForURL(/\/login/);
  await page.getByLabel(/Email/i).fill(`${unique}@test.edu`);
  await page.getByLabel(/^Password$/i).fill("StrongPass123!");
  await page.getByRole("button", { name: /Sign In|Log In/i }).click();
  await page.waitForURL(/\/dashboard/);

  // Initial load: no active swing class
  await expect(page.locator("html")).not.toHaveClass(/dashboard-swing-active/);
  const stage = page.locator(".dashboard-swing-stage");
  await expect(stage).toHaveAttribute("data-route-key", "overview");

  // Stationary header & no horizontal overflow
  const overflowInitial = await page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth
  );
  expect(overflowInitial).toBe(true);

  // Navigate to Materials -> route key updates cleanly
  await page.goto("/dashboard/materials");
  await expect(stage).toHaveAttribute("data-route-key", "materials");

  // Query-param-only change within same section stays on materials
  await page.goto("/dashboard/materials?topic=RAM");
  await expect(stage).toHaveAttribute("data-route-key", "materials");

  // Rapid consecutive navigation settles on final route & leaves no stuck overlay
  await page.goto("/dashboard/quizzes");
  await page.goto("/dashboard/mistakes");
  await page.goto("/dashboard/adaptive");
  await expect(stage).toHaveAttribute("data-route-key", "adaptive");
  await expect(page.locator("html")).not.toHaveClass(/dashboard-swing-active/);

  const overflowAfter = await page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth
  );
  expect(overflowAfter).toBe(true);
});
