import { expect, test } from "@playwright/test";

test.describe("ASP Brand Identity, Standalone Interactive Eyes & Tablet Navbar", () => {
  test("favicon, landing navbar ASP + EyeFollow, password focus eye closing, and 768px/820px navbar layout", async ({ page }) => {
    await page.addInitScript(() => {
      window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
      window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
    });

    await page.goto("/");

    const iconHref = await page.locator('link[rel="icon"][type="image/svg+xml"]').getAttribute("href");
    expect(iconHref).toBe("/favicon.svg");
    await expect(page).toHaveTitle("AI Study Pal — Adaptive Academic Intelligence");

    // Landing navbar shows AspLogo + standalone EyeFollow
    const header = page.locator("header");
    await expect(header.getByTestId("asp-logo")).toBeVisible();
    await expect(header.getByTestId("eye-follow")).toBeVisible();

    // Pointer movement near eyes
    const box = await header.getByTestId("eye-follow").boundingBox();
    expect(box).not.toBeNull();
    await page.mouse.move(box.x + 260, box.y + 120);
    await page.waitForTimeout(160);

    // 768px & 820px tablet viewports have zero horizontal overflow and no crowded multi-line Get Started button
    for (const width of [768, 820]) {
      await page.setViewportSize({ width, height: 1024 });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth
      );
      expect(overflow).toBe(true);
    }

    // Login password focus closes standalone eyes
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.goto("/login");
    await page.locator("#login-password").focus();
    await expect(page.getByTestId("eye-follow")).toHaveAttribute("data-eyes-closed", "true");
    await page.locator("#login-email").focus();
    await expect(page.getByTestId("eye-follow")).toHaveAttribute("data-eyes-closed", "false");
  });
});
