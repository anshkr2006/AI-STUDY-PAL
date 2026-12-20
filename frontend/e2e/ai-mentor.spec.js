import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

function syntheticPdf(lines) {
  const stream =
    "BT /F1 12 Tf 72 740 Td " +
    lines
      .map(
        (line, index) =>
          `${index ? "0 -18 Td " : ""}(${line.replace(/[()\\]/g, "\\$&")}) Tj`
      )
      .join("\n") +
    " ET";
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
  ];
  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((object, index) => {
    offsets.push(Buffer.byteLength(pdf));
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  });
  const start = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${offsets.length}\n0000000000 65535 f \n`;
  pdf += offsets
    .slice(1)
    .map((offset) => `${String(offset).padStart(10, "0")} 00000 n \n`)
    .join("");
  pdf += `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
  return Buffer.from(pdf);
}

test("AI Mentor chat, citations, fallback, history persistence, and responsive layout", async ({ page }, testInfo) => {
  const theme = testInfo.project.metadata.theme;
  const projectName = testInfo.project.name;
  const isMobile = projectName.startsWith("mobile");
  const email = `mentor-e2e-${randomUUID()}@example.test`;
  const password = "Password123!";
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));

  await page.route("**/*", (route) =>
    route.request().url().startsWith("http://127.0.0.1:5188/")
      ? route.continue()
      : route.abort()
  );
  await page.addInitScript((t) => {
    localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  // Register & login
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Mentor E2E Student");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("heading", { name: "Sign in to your account" })).toBeVisible();

  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.locator("html")).toHaveAttribute("data-theme", theme);

  // Create synthetic subject + upload synthetic PDF notes
  await page.goto("/dashboard/subjects");
  await page.getByRole("button", { name: "Add Subject" }).click();
  await page.getByLabel("Subject Name").fill("DECA");
  await page.getByRole("button", { name: "Create Subject" }).click();
  await expect(page.getByRole("heading", { name: "DECA", exact: true })).toBeVisible();

  await page.goto("/dashboard/materials");
  await page.getByRole("button", { name: /Upload PDF/ }).click();
  await page.getByLabel("Document Type").selectOption("notes");
  await page.getByLabel("Document Title").fill("DECA K-Map Notes");
  await page.locator('input[type="file"]').setInputFiles({
    name: "deca_kmap.pdf",
    mimeType: "application/pdf",
    buffer: syntheticPdf([
      "Karnaugh map (K-map) is a graphical method to simplify Boolean algebra expressions.",
      "Group adjacent 1s in powers of two (1, 2, 4, 8) to eliminate redundant literals.",
      "SOP uses minterms while POS uses maxterms for canonical simplification.",
    ]),
  });
  const uploadRes = page.waitForResponse(
    (r) => r.url().endsWith("/api/documents") && r.request().method() === "POST"
  );
  await page.getByRole("button", { name: "Upload & Extract" }).click();
  expect((await uploadRes).status()).toBe(201);
  await expect(page.getByText("DECA K-Map Notes", { exact: true }).first()).toBeVisible();

  // Navigate to AI Mentor
  await page.goto("/dashboard/mentor");
  await expect(page.getByRole("region", { name: "AI Academic Mentor" })).toBeVisible();
  await expect(page.getByText("Explain a topic from my notes.")).toBeVisible();
  await expect(page.getByText(/\d+\/50 left/)).toBeVisible();

  // Select subject and preview shared context
  const subjectOption = await page
    .getByLabel("Subject scope")
    .locator("option", { hasText: "DECA" })
    .getAttribute("value");
  await page.getByLabel("Subject scope").selectOption(subjectOption);

  // Send question (consent is off in Settings -> expects honest offline fallback + citation)
  const composer = page.getByLabel("Message AI Mentor");
  await composer.fill("Explain K-map from my notes");
  await page.getByRole("button", { name: "Send message" }).click();

  await expect(page.getByText("Local Fallback (Offline)").first()).toBeVisible();
  const citationBtn = page.getByRole("button", { name: /DECA K-Map Notes, p\. 1/ }).first();
  await expect(citationBtn).toBeVisible();

  // Open context preview disclosure
  await page.getByRole("button", { name: "What will be shared?" }).click();
  await expect(page.getByText(/Context Shared for This Query/)).toBeVisible();

  // Capture screenshot if requested via env var
  if (process.env.CAPTURE_MENTOR_SHOTS) {
    const outDir = process.env.CAPTURE_MENTOR_SHOTS;
    fs.mkdirSync(outDir, { recursive: true });
    await page.waitForTimeout(300);
    await page.screenshot({
      path: path.join(outDir, `mentor-${projectName}.png`),
      fullPage: false,
    });
  }

  // Click citation pill to verify excerpt modal
  await citationBtn.click();
  const citationDialog = page.getByRole("dialog", { name: "Citation excerpt" });
  await expect(citationDialog).toBeVisible();
  await expect(citationDialog.getByText(/graphical method to simplify Boolean/)).toBeVisible();
  if (process.env.CAPTURE_MENTOR_SHOTS && !isMobile && theme === "dark") {
    await page.screenshot({
      path: path.join(process.env.CAPTURE_MENTOR_SHOTS, "mentor-citation-modal-dark.png"),
      fullPage: false,
    });
  }
  await citationDialog.getByText("Close", { exact: true }).click();

  // Verify conversation persistence after reload
  await page.reload();
  await expect(page.getByRole("region", { name: "AI Academic Mentor" })).toBeVisible();
  await expect(page.locator("article").getByText("Explain K-map from my notes").first()).toBeVisible();

  // Verify mobile drawer opens cleanly
  if (isMobile) {
    await page.getByRole("button", { name: "Open chat history" }).click();
    await expect(page.getByRole("dialog", { name: "Conversation history" })).toBeVisible();
    await page.getByRole("button", { name: "Close drawer" }).click();
  }

  expect(errors).toEqual([]);
});
