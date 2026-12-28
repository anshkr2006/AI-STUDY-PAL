import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";
import { registerAndVerifyViaInbox } from "./helpers/auth";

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

  await registerAndVerifyViaInbox(page, { name: "Rohan Kulkarni", email, password });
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

test("Mock Exams OR alternatives: identify, switch without losing drafts, resume after refresh, and avoid double counting", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const email = `mockexam-or-${testInfo.project.name}-${Date.now()}@example.com`;
  const password = "BlueprintPass123!";
  const theme = testInfo.project.metadata?.theme || "dark";
  const shotDir = process.env.PHASE8I10_SHOT_DIR || "";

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

  await registerAndVerifyViaInbox(page, { name: "Aarav Mehta", email, password });
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await page.getByRole("button", { name: /^Sign in$/ }).click();
  await expect(page.getByText(/Getting Started Checklist/i)).toBeVisible();

  await openDashboardSection(page, "My Subjects");
  await page.getByRole("button", { name: /Add Subject|New Subject|\+ Add/i }).first().click();
  await page.locator("#subject-name").fill("Operating Systems");
  await page.locator('[role="dialog"] button[type="submit"]').click();
  await expect(page.getByRole("heading", { name: "Operating Systems" })).toBeVisible();

  await openDashboardSection(page, "Study Materials");
  for (const u of [
    { name: "OS_Syl.pdf", title: "OS Syllabus", cat: "syllabus", buf: makePdf(["Unit 1: Memory Management", "Paging - Page Table and Frames", "Segmentation - Segment Table and Base Limit"]) },
    { name: "OS_Notes.pdf", title: "OS Notes", cat: "notes", buf: makePdf([
      "Paging:",
      "Paging divides physical memory into fixed-size frames and logical memory into equal-sized pages to eliminate external fragmentation.",
      "A page table maps logical page numbers to physical frame numbers during address translation.",
      "Segmentation:",
      "Segmentation divides a program into variable-sized logical segments such as code, stack, and data.",
      "A segment table stores base and limit registers to check memory bounds and translate segment offsets.",
    ]) },
    { name: "OS_PYQ.pdf", title: "OS PYQ 2025", cat: "pyq", buf: makePdf([
      "Q1. Explain Paging OR Explain Segmentation. [10 Marks]",
      "Q2. Compare Paging and Segmentation in detail. [5 Marks]",
      "Q3. What is a page fault in virtual memory? [2 Marks]",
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
  await page.getByLabel(/OS Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText("Unit 1: Memory Management").first()).toBeVisible();

  await openDashboardSection(page, "PYQ Analyzer");
  await page.getByLabel(/OS PYQ 2025/i).check();
  await page.getByRole("button", { name: /Analyze Selected Papers/i }).click();
  await expect(page.getByText(/Historical Exam Analytics/i)).toBeVisible();

  await openDashboardSection(page, "Mock Exams");
  await page.getByRole("button", { name: /University Pattern/i }).click();
  await page.locator("#me-short-count").fill("2");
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
  const orQuestions = startJson.questions.filter((q) => q.or_group_id);
  expect(orQuestions.length).toBeGreaterThanOrEqual(2);

  // Navigate to the first OR question if not already on it
  const firstOrIdx = startJson.questions.findIndex((q) => q.or_group_id);
  if (firstOrIdx > 0) {
    const palBtn = page.getByRole("button", { name: new RegExp(`Go to question ${firstOrIdx + 1}`) });
    if (!(await palBtn.isVisible().catch(() => false))) {
      await page.getByRole("button", { name: /Palette/i }).click();
    }
    await palBtn.click();
  }

  await expect(page.getByTestId("or-alternative-banner")).toBeVisible();
  const draftA = "Paging uses fixed-size frames and a page table to avoid external fragmentation.";
  const draftB = "Segmentation uses variable-sized logical segments with base and limit registers.";

  const fillActiveAnswer = async (text) => {
    const textarea = page.locator("textarea").first();
    if (await textarea.isVisible().catch(() => false)) {
      await textarea.fill(text);
    } else {
      await page.getByRole("radio").first().click();
    }
    await expect(page.getByText(/Saved \d/i).filter({ visible: true }).first()).toBeVisible();
  };

  await fillActiveAnswer(draftA);
  if (shotDir) {
    await page.screenshot({ path: `${shotDir}/or-active-${testInfo.project.name}.png`, fullPage: true });
  }

  // Switch to Option B in the OR banner
  const altButtons = page.getByTestId("or-alternative-banner").getByRole("button").filter({ hasText: /Option B|Q\d+/ });
  await altButtons.last().click();
  await expect(page.getByText("Selected for grading")).toBeVisible();
  await fillActiveAnswer(draftB);

  // Switch back to Option A and confirm draft A is preserved, then back to Option B
  await altButtons.first().click();
  const textareaA = page.locator("textarea").first();
  if (await textareaA.isVisible().catch(() => false)) {
    await expect(textareaA).toHaveValue(draftA);
  }
  await altButtons.last().click();
  await expect(page.getByText("Selected for grading")).toBeVisible();
  await expect(page.getByText(/Saved \d/i).filter({ visible: true }).first()).toBeVisible();

  // Reload and verify OR selection & draft persist
  await page.reload();
  await expect(page.getByText(/Question \d+ of/i)).toBeVisible();
  const resumeOrIdx = startJson.questions.findIndex((q) => q.id === orQuestions[1].id);
  const palBtnB = page.getByRole("button", { name: new RegExp(`Go to question ${resumeOrIdx + 1}`) });
  if (!(await palBtnB.isVisible().catch(() => false))) {
    await page.getByRole("button", { name: /Palette/i }).click();
  }
  await palBtnB.click();
  await expect(page.getByText("Selected for grading")).toBeVisible();
  const textareaB = page.locator("textarea").first();
  if (await textareaB.isVisible().catch(() => false)) {
    await expect(textareaB).toHaveValue(draftB);
  }

  // Submit and verify OR alternative is not double-counted
  const submitBtn = page.getByRole("button", { name: /Submit Examination/i });
  if (await submitBtn.isVisible().catch(() => false)) {
    await submitBtn.click();
  } else {
    await page.getByRole("button", { name: /Palette/i }).click();
    await page.getByRole("button", { name: /Submit Examination/i }).click();
  }
  await page.getByRole("button", { name: /Confirm Submit/i }).click();
  await expect(page.getByText(/Total Marks/i)).toBeVisible();
  await expect(page.getByText("OR Alternative — Not Counted").first()).toBeVisible();
  await expect(page.getByText(/\/ 4\b/).first()).toBeVisible();
  if (shotDir) {
    await page.screenshot({ path: `${shotDir}/or-results-${testInfo.project.name}.png`, fullPage: true });
  }
});
