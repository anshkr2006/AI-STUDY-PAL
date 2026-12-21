/**
 * Navigate to a dashboard sidebar section across both desktop and mobile viewports.
 * Opens the mobile navigation drawer when the toggle button is visible.
 */
export async function openDashboardSection(page, label) {
  const mobileMenuBtn = page.getByRole("button", { name: "Open navigation menu" });
  if (await mobileMenuBtn.isVisible()) {
    await mobileMenuBtn.click();
  }
  await page.getByRole("button", { name: label }).click();
}
