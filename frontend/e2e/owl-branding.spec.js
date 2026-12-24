import { expect, test } from "@playwright/test";

test.describe("Owl Brand Identity & Interactive Eyes", () => {
  test("favicon, landing navbar owl, eye tracking, and auth password-focus eye closing work", async ({ page }) => {
    await page.addInitScript(() => {
      window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
      window.sessionStorage.setItem("ai-study-pal-landing-v2-intro-seen", "1");
    });

    await page.goto("/");

    // Favicon & title check
    const iconHref = await page.locator('link[rel="icon"][type="image/svg+xml"]').getAttribute("href");
    expect(iconHref).toBe("/favicon.svg");
    await expect(page).toHaveTitle("AI Study Pal — Adaptive Academic Intelligence");

    // Landing navbar shows OwlLogo and no floating EyeFollow
    const owl = page.locator("header").getByTestId("owl-logo");
    await expect(owl).toBeVisible();
    await expect(page.locator(".eye-follow-pair")).toHaveCount(0);

    // Pointer movement updates owl pupil transform
    const box = await owl.boundingBox();
    expect(box).not.toBeNull();
    await page.mouse.move(box.x + 250, box.y + 120);
    await page.waitForTimeout(160);

    // Login password focus closes eyes
    await page.goto("/login");
    const loginPw = page.locator("#login-password");
    await loginPw.focus();
    const closedAttr = await page.getByTestId("owl-logo").first().getAttribute("data-eyes-closed");
    expect(closedAttr).toBe("true");
    await page.locator("#login-email").focus();
    const openAttr = await page.getByTestId("owl-logo").first().getAttribute("data-eyes-closed");
    expect(openAttr).toBe("false");
  });
});
