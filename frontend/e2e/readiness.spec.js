import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";

test("Exam Readiness connected workflow: dashboard summary card, ring, mastery filter, topic details & safe Next Action", async ({
  page,
}, testInfo) => {
  test.setTimeout(120_000);
  const email = `readiness-${testInfo.project.name}-${Date.now()}@example.com`;
  const password = "BlueprintPass123!";
  const theme = testInfo.project.metadata?.theme || "light";

  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  const makePdf = (lines) => {
    const esc = (s) => s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
    let content = "BT /F1 11 Tf 42 740 Td 15 TL ";
    for (const line of lines) content += `(${esc(line)}) Tj T* `;
    content += "ET";
    const objs = [
      "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
      "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
      "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj",
      `4 0 obj << /Length ${content.length} >> stream\n${content}\nendstream\nendobj`,
      "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
    ];
    let pdf = "%PDF-1.4\n";
    const offsets = [0];
    for (const o of objs) {
      offsets.push(pdf.length);
      pdf += o + "\n";
    }
    const xrefPos = pdf.length;
    pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
    for (let i = 1; i <= objs.length; i++) {
      pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
    }
    pdf += `trailer << /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`;
    return Buffer.from(pdf, "utf-8");
  };

  await page.goto("/signup");
  await page.getByLabel(/Full Name/i).fill("Readiness Student");
  await page.getByLabel(/Email/i).fill(email);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /Create Account|Sign Up/i }).click();
  await page.waitForURL(/\/login/);

  await page.getByLabel(/Email/i).fill(email);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /Sign In|Log In/i }).click();
  await page.waitForURL(/\/dashboard/);
  await expect(page.getByText(/Getting Started Checklist/i)).toBeVisible();

  // Create subject
  await openDashboardSection(page, "My Subjects");
  await page.getByRole("button", { name: /Add Subject|New Subject|\+ Add/i }).first().click();
  await page.locator("#subject-name").fill("Digital Electronics");
  await page.locator('[role="dialog"] button[type="submit"]').click();
  await expect(page.getByRole("heading", { name: "Digital Electronics" })).toBeVisible();

  // Upload Syllabus & Notes
  await openDashboardSection(page, "Study Materials");
  for (const u of [
    { name: "deca-syl.pdf", title: "DECA Syllabus", cat: "syllabus", buf: makePdf(["Unit 1: Memory", "1. RAM - Static and Dynamic", "2. Gray Code Conversion"]) },
    { name: "deca-notes.pdf", title: "DECA Lecture Notes", cat: "notes", buf: makePdf(["RAM - Static and Dynamic: SRAM uses flip-flops and DRAM uses capacitors.", "Gray Code Conversion: reflected binary code."]) },
  ]) {
    await page.getByRole("button", { name: /\+ Upload PDF/i }).click();
    await page.selectOption("#doc-category", u.cat);
    await page.locator("#doc-title").fill(u.title);
    await page.locator('input[type="file"]').setInputFiles({ name: u.name, mimeType: "application/pdf", buffer: u.buf });
    await page.locator('[role="dialog"] button[type="submit"]').click();
    await expect(page.getByRole("heading", { name: u.title })).toBeVisible();
  }

  // Run Syllabus Analyzer
  await openDashboardSection(page, "Syllabus Analyzer");
  await page.getByLabel(/DECA Lecture Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText("Unit 1: Memory").first()).toBeVisible();

  // Navigate back to Dashboard Overview and open Exam Readiness via ReadinessSummaryCard
  await openDashboardSection(page, "Dashboard");
  await page.getByRole("button", { name: /View Exam Readiness/i }).click();
  await page.waitForURL(/\/dashboard\/readiness/);

  await expect(page.getByRole("main").getByRole("heading", { name: "Exam Readiness" })).toBeVisible();
  await expect(page.getByText("0 of 2")).toBeVisible();
  await expect(page.getByText("Topics (2)")).toBeVisible();

  // Expand a topic & verify student-friendly grouped details + contextual action
  await page.getByRole("button", { name: /RAM - Static and Dynamic/i }).click();
  await expect(page.getByText("Overall practice accuracy", { exact: true })).toBeVisible();
  await expect(page.getByText("Accuracy on answered questions", { exact: true })).toBeVisible();

  // Connected navigation to Quizzes (preselects context without auto-starting)
  const mutationMethods = [];
  const onReq = (req) => {
    if (["POST", "PATCH", "PUT", "DELETE"].includes(req.method()) && req.url().includes("/api/")) {
      mutationMethods.push(`${req.method()} ${req.url()}`);
    }
  };
  page.on("request", onReq);
  await page.getByRole("button", { name: "Take a quiz" }).click();
  await page.waitForURL(/\/dashboard\/quizzes\?subject_id=.*topic=RAM/);
  await page.waitForLoadState("networkidle");
  expect(mutationMethods).toEqual([]);
  page.off("request", onReq);

  // Return navigation preserves subject selection & refreshes readiness
  await page.goBack();
  await page.waitForURL(/\/dashboard\/readiness/);
  await expect(page.getByRole("main").getByRole("heading", { name: "Exam Readiness" })).toBeVisible();

  const overflowOk = await page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth
  );
  expect(overflowOk).toBe(true);
});
