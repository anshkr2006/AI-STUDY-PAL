import { expect, test } from "@playwright/test";

test.describe("Landing Experience V2 — GSAP Cinematic Intro", () => {
  test("feature-disabled state runs original loader directly to homepage without cinematic intro", async ({ page }) => {
    await page.addInitScript(() => {
      window.__AI_STUDY_PAL_LANDING_V2__ = false;
    });

    await page.goto("/");
    // Wait for original loader or skip it if still visible
    const loader = page.getByTestId("blueprint-intro");
    if (await loader.isVisible().catch(() => false)) {
      await loader.getByRole("button", { name: /skip intro/i }).click();
    }

    await expect(page.getByTestId("cinematic-intro")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /study with/i })).toBeVisible();
  });

  test("reduced-motion bypasses cinematic intro and shows original homepage immediately", async ({ browser, baseURL }) => {
    const context = await browser.newContext({
      baseURL,
      reducedMotion: "reduce",
    });
    const page = await context.newPage();
    await page.addInitScript(() => {
      window.__AI_STUDY_PAL_LANDING_V2__ = true;
    });

    await page.goto("/");
    await expect(page.getByTestId("blueprint-intro")).toHaveCount(0);
    await expect(page.getByTestId("cinematic-intro")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /study with/i })).toBeVisible();
    await context.close();
  });

  test("enabled flow: original loader -> cinematic intro -> skip/pause/escape -> interactive homepage + session replay prevention", async ({
    browser,
    baseURL,
  }, testInfo) => {
    const isMobile = testInfo.project.name.startsWith("mobile");
    const theme = testInfo.project.metadata?.theme || "dark";
    const context = await browser.newContext({
      baseURL,
      reducedMotion: "no-preference",
      viewport: isMobile ? { width: 390, height: 844 } : { width: 1366, height: 768 },
      colorScheme: theme,
    });
    const page = await context.newPage();
    await page.addInitScript(() => {
      window.__AI_STUDY_PAL_LANDING_V2__ = true;
    });

    await page.goto("/");

    // 1. Original 0-100% loader runs first
    const loader = page.getByTestId("blueprint-intro");
    await expect(loader).toBeVisible();
    await expect(page.getByTestId("cinematic-intro")).toHaveCount(0);

    // 2. After original loader finishes naturally (~2.8s), GSAP cinematic intro starts automatically
    const cinematic = page.getByTestId("cinematic-intro");
    await expect(cinematic).toBeVisible({ timeout: 8000 });
    await expect(page.getByText(/welcome to/i)).toBeVisible();

    // Check zero horizontal overflow on current viewport
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth
    );
    expect(overflow).toBe(true);

    // 3. Pause and Resume controls work
    const pauseBtn = page.getByTestId("cinematic-pause-btn");
    await pauseBtn.click();
    await expect(pauseBtn).toHaveAttribute("aria-pressed", "true");
    await pauseBtn.click();
    await expect(pauseBtn).toHaveAttribute("aria-pressed", "false");

    // 4. Skip intro -> opens EntrySelectionModal, closing it reveals interactive homepage
    await page.getByTestId("cinematic-skip-btn").click();
    await expect(cinematic).toHaveCount(0);
    const entryDialog = page.getByRole("dialog");
    await expect(entryDialog).toBeVisible();
    await entryDialog.getByRole("button", { name: /Close/i }).click();
    await expect(entryDialog).toBeHidden();
    await expect(page.getByRole("heading", { name: /study with/i })).toBeVisible();

    // 5. Original homepage FAQ and navigation work
    const faqBtn = page.getByRole("button", { name: /how does syllabus analysis work/i });
    await faqBtn.scrollIntoViewIfNeeded();
    await faqBtn.click();
    await expect(page.getByText(/extracts units and topics from your syllabus pdf/i)).toBeVisible();

    // 6. Session replay prevention: navigating to /login and back to / does not replay intro
    await page.goto("/login");
    await expect(page.getByTestId("cinematic-intro")).toHaveCount(0);
    await page.goto("/");
    await expect(page.getByTestId("cinematic-intro")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /study with/i })).toBeVisible();

    await context.close();
  });

  test("Escape key dismisses cinematic intro cleanly", async ({ browser, baseURL }) => {
    const context = await browser.newContext({
      baseURL,
      reducedMotion: "no-preference",
      viewport: { width: 1366, height: 768 },
    });
    const page = await context.newPage();
    await page.addInitScript(() => {
      window.__AI_STUDY_PAL_LANDING_V2__ = true;
    });

    await page.goto("/");
    const loader = page.getByTestId("blueprint-intro");
    await expect(loader).toBeVisible();
    await loader.getByRole("button", { name: /skip intro/i }).click();

    const cinematic = page.getByTestId("cinematic-intro");
    await expect(cinematic).toBeVisible({ timeout: 6000 });
    await page.keyboard.press("Escape");
    await expect(cinematic).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /study with/i })).toBeVisible();

    await context.close();
  });
});
