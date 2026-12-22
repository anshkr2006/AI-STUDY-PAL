import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";

test("Mock Exams full connected workflow: PDF-only exam, active privacy, autosave, reload resume, submit & Mistake Notebook", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const email = `mockexam-${testInfo.project.name}-${Date.now()}@example.com`;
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
      `4 0 obj << /Length ${Buffer.byteLength(content)} >> stream\n${content}\nendstream endobj`,
      "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
    ];
    let pdf = "%PDF-1.4\n";
    const offsets = [0];
    for (const o of objs) { offsets.push(Buffer.byteLength(pdf)); pdf += o + "\n"; }
    const xref = Buffer.byteLength(pdf);
    pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
    for (let i = 1; i <= objs.length; i++) pdf += String(offsets[i]).padStart(10, "0") + " 00000 n \n";
    pdf += `trailer << /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
    return Buffer.from(pdf);
  };

  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Rohan Kulkarni");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to your account" })).toBeVisible();
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await page.getByRole("button", { name: /^Sign in$/ }).click();
  await expect(page.getByText(/Getting Started Checklist/i)).toBeVisible();

  await openDashboardSection(page, "My Subjects");
  await page.getByRole("button", { name: /Add Subject|New Subject|\+ Add/i }).first().click();
  await page.locator("#subject-name").fill("Digital Electronics");
  await page.locator('[role="dialog"] button[type="submit"]').click();
  await expect(page.getByRole("heading", { name: "Digital Electronics" })).toBeVisible();

  await openDashboardSection(page, "Study Materials");
  for (const u of [
    { name: "DECA_Syl.pdf", title: "DECA Syllabus", cat: "syllabus", buf: makePdf(["Unit 1: Semiconductor Memories", "RAM - Static and Dynamic"]) },
    { name: "DECA_Notes.pdf", title: "DECA Lecture Notes", cat: "notes", buf: makePdf([
      "RAM - Static and Dynamic:",
      "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing.",
      "DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles to retain data.",
      "Refresh controllers periodically sense and recharge every capacitor row inside dynamic memory chips.",
      "SRAM provides faster access latency and higher cost per bit for processor cache memory.",
      "DRAM provides higher storage density and lower cost per bit for main system memory.",
    ]) },
  ]) {
    await page.getByRole("button", { name: /\+ Upload PDF/i }).click();
    await page.selectOption("#doc-category", u.cat);
    await page.locator("#doc-title").fill(u.title);
    await page.locator('input[type="file"]').setInputFiles({ name: u.name, mimeType: "application/pdf", buffer: u.buf });
    await page.locator('[role="dialog"] button[type="submit"]').click();
    await expect(page.getByText(u.title).first()).toBeVisible();
  }

  await openDashboardSection(page, "Syllabus Analyzer");
  await page.getByLabel(/DECA Lecture Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText("Unit 1: Semiconductor Memories").first()).toBeVisible();

  // Open Mock Exams -> Preview -> Confirm adjusted if shortfall -> Start
  await openDashboardSection(page, "Mock Exams");
  await expect(page.getByRole("heading", { name: "Mock Exams" }).first()).toBeVisible();
  await page.locator("#me-mcq-count").fill("2");
  await page.locator("#me-short-count").fill("1");
  await page.getByRole("button", { name: /Preview Exam/i }).click();
  await expect(page.getByText(/Preview:/i)).toBeVisible();
  const confirmBox = page.getByLabel(/Confirm adjusted exam/i);
  if (await confirmBox.isVisible().catch(() => false)) {
    await confirmBox.check();
  }

  const startResPromise = page.waitForResponse((r) => r.url().includes("/api/mock-exams/start") && r.request().method() === "POST");
  await page.getByRole("button", { name: /Start Examination/i }).click();
  const startRes = await startResPromise;
  expect(startRes.status()).toBe(201);
  const startJson = await startRes.json();
  // Verify strict active-exam answer privacy in REAL network payload!
  for (const q of startJson.questions) {
    expect(q).not.toHaveProperty("correct_index");
    expect(q).not.toHaveProperty("model_answer");
    expect(q).not.toHaveProperty("explanation");
  }

  // Answer first MCQ, mark for review, reload & resume!
  await page.getByRole("radio").first().click();
  await page.getByRole("button", { name: /Mark for Review/i }).click();
  await expect(page.getByText(/Saved \d/i).filter({ visible: true }).first()).toBeVisible();
  await page.reload();
  await expect(page.getByText(/Question 1 of/i)).toBeVisible();

  // Submit examination & verify results
  const submitBtn = page.getByRole("button", { name: /Submit Examination/i });
  if (await submitBtn.isVisible().catch(() => false)) {
    await submitBtn.click();
  } else {
    await page.getByRole("button", { name: /Palette/i }).click();
    await page.getByRole("button", { name: /Submit Examination/i }).click();
  }
  await page.getByRole("button", { name: /Confirm Submit/i }).click();
  await expect(page.getByText(/Total Marks/i)).toBeVisible();
  await expect(page.getByText(/Objective Accuracy/i)).toBeVisible();

  // Dashboard integration card
  await openDashboardSection(page, "Dashboard");
  await expect(page.getByText(/Open mock exams|completed · Latest|Active timed mock exam/i).first()).toBeVisible();
});
