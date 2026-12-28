import { expect, test } from "@playwright/test";
import { registerAndVerifyViaInbox } from "./helpers/auth";
import fs from "node:fs";
import path from "node:path";
import { openDashboardSection } from "./helpers/nav";

function makePdfBuffer(lines) {
  const esc = (s) =>
    s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
  const wrapped = [];
  for (const rawLine of lines) {
    const words = String(rawLine).split(/\s+/);
    let cur = "";
    for (const w of words) {
      if (cur && cur.length + 1 + w.length > 82) {
        wrapped.push(cur);
        cur = w;
      } else {
        cur = cur ? `${cur} ${w}` : w;
      }
    }
    if (cur) wrapped.push(cur);
  }
  let content = "BT /F1 11 Tf 42 740 Td 14 TL ";
  for (const line of wrapped) content += `(${esc(line)}) Tj T* `;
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
  for (const o of objs) {
    offsets.push(Buffer.byteLength(pdf));
    pdf += o + "\n";
  }
  const xref = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objs.length; i++) {
    pdf += String(offsets[i]).padStart(10, "0") + " 00000 n \n";
  }
  pdf += `trailer << /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf);
}

function getLocalFutureDateIso(daysAhead) {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate()
  ).padStart(2, "0")}`;
}

test("strict connected DECA academic workflow with zero empty-form false positives", async ({
  page,
}, testInfo) => {
  test.setTimeout(180_000);
  const evidenceDir = process.env.PHASE7E1_EVIDENCE_DIR || "";
  const shots = [];
  const snap = async (file, label) => {
    if (!evidenceDir) return;
    await page.waitForTimeout(300);
    const full = path.join(evidenceDir, file);
    await page.screenshot({ path: full, type: "jpeg", quality: 82 });
    shots.push({ file: full, label });
  };

  const uid = `${testInfo.project.name}-${Date.now()}`;
  const email = `deca-${uid}@example.com`;
  const password = "BlueprintPass123!";
  const subjectName = "Digital Electronics & Computer Architecture";

  // Pre-create synthetic DECA PDFs with rich explanatory content
  const sBuf = makePdfBuffer([
    "Digital Electronics and Computer Architecture Syllabus",
    "Unit 1: Number Systems and Boolean Algebra",
    "Gray Code Conversion, 4-variable K-Map minimization, Excess-3 code.",
    "Unit 2: Semiconductor Memories",
    "RAM - Static and Dynamic, ROM, PROM, EPROM.",
    "Unit 3: Combinational and Sequential Circuits",
    "Full Adder, Flip-Flops, Moore and Mealy State Machines.",
  ]);
  const nBuf = makePdfBuffer([
    "DECA Lecture Notes - Unit 1, Unit 2 and Unit 3",
    "SRAM (Static RAM) stores each bit using a bistable flip-flop latch made of transistors. SRAM retains data while power is supplied without periodic refreshing. SRAM offers very fast access speed, higher cost per bit, and is used for CPU cache memory.",
    "DRAM (Dynamic RAM) stores each bit as electrical charge inside a tiny capacitor. Because capacitors leak charge over time, DRAM requires periodic refresh cycles. DRAM is slower than SRAM, lower cost per bit, higher density, and is used for main system RAM.",
    "Gray Code Conversion is an unweighted reflected binary code where consecutive numbers differ by only one bit, whereas standard binary is a weighted code where multiple bits can change simultaneously.",
    "Because Gray code prevents multi-bit transitions, it eliminates transient glitches without requiring extra synchronization latches in rotary encoders.",
    "A 4-variable K-Map groups adjacent minterms in powers of two to obtain minimal sum-of-products boolean expressions.",
    "A Full Adder adds three input bits A, B, and Cin to produce Sum = A xor B xor Cin and Carry = AB + Cin(A xor B).",
    "Flip-Flops are bistable sequential elements that store one bit of state synchronized by a clock edge.",
    "Moore state machine outputs depend solely on the current state, whereas Mealy state machine outputs depend on both the current state and the current input.",
  ]);
  const p24Buf = makePdfBuffer([
    "End Semester Examination 2024 - DECA",
    "Q1. Differentiate between SRAM and DRAM in terms of storage cell, refresh requirement, speed, and cost. [6 marks]",
    "Q2. Explain Gray Code Conversion with an example. [4 marks]",
    "Q3. Compare Moore and Mealy state machines. [6 marks]",
  ]);
  const p25Buf = makePdfBuffer([
    "End Semester Examination 2025 - DECA",
    "Q1. Explain why DRAM requires periodic refreshing whereas SRAM does not. [6 marks]",
    "Q2. Design a Full Adder using two half adders. [5 marks]",
    "Q3. Simplify a 4-variable K-Map expression. [8 marks]",
  ]);

  // 1. Register & Login
  await page.addInitScript(() => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", "light");
  });
  await registerAndVerifyViaInbox(page, { name: "Aarav Sharma", email, password });
  await expect(page.getByRole("heading", { name: "Sign in to your account" })).toBeVisible();
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await page.getByRole("button", { name: /^Sign in$/ }).click();
  await expect(page.getByText(/Getting Started Checklist/i)).toBeVisible();

  // 2. Create Subject
  await openDashboardSection(page, "My Subjects");
  await page.getByRole("button", { name: /Add Subject|New Subject|\+ Add/i }).first().click();
  await page.locator("#subject-name").fill(subjectName);
  const codeField = page.locator("#subject-code");
  if (await codeField.isVisible()) await codeField.fill("ECL-201");
  await page.locator('[role="dialog"] button[type="submit"]').click();
  await expect(page.getByRole("heading", { name: subjectName })).toBeVisible();

  // 3. Upload 4 PDFs with EXACT #doc-category selection & verify persistence across reload
  await openDashboardSection(page, "Study Materials");
  const uploads = [
    { name: "DECA_Syllabus.pdf", buffer: sBuf, category: "syllabus", title: "DECA Syllabus" },
    { name: "DECA_Lecture_Notes.pdf", buffer: nBuf, category: "notes", title: "DECA Lecture Notes" },
    { name: "DECA_PYQ_2024.pdf", buffer: p24Buf, category: "pyq", title: "DECA PYQ 2024" },
    { name: "DECA_PYQ_2025.pdf", buffer: p25Buf, category: "pyq", title: "DECA PYQ 2025" },
  ];
  for (const u of uploads) {
    await page.getByRole("button", { name: /\+ Upload PDF/i }).click();
    await expect(page.locator("#doc-category")).toBeVisible();
    await page.selectOption("#doc-category", u.category);
    await expect(page.locator("#doc-category")).toHaveValue(u.category);
    await page.locator("#doc-title").fill(u.title);
    await page.setInputFiles("#doc-file", {
      name: u.name,
      mimeType: "application/pdf",
      buffer: u.buffer,
    });
    await page.locator('[role="dialog"] button[type="submit"]').click();
    await expect(page.getByText(`"${u.title}" uploaded`)).toBeVisible();
    await expect(page.locator('[role="dialog"]')).toBeHidden();
  }

  await page.reload();
  await expect(page.getByText("4 PDFs")).toBeVisible();
  await snap("01-materials-4pdfs.jpg", "Materials Library (4 Categorized PDFs)");

  await page.selectOption('select[aria-label="Filter by category"]', "notes");
  await expect(page.getByText("DECA Lecture Notes")).toBeVisible();
  await expect(page.getByText("DECA PYQ 2024")).toBeHidden();
  await page.selectOption('select[aria-label="Filter by category"]', "syllabus");
  await expect(page.getByText("DECA Syllabus")).toBeVisible();
  await page.selectOption('select[aria-label="Filter by category"]', "pyq");
  await expect(page.getByText("DECA PYQ 2024")).toBeVisible();
  await expect(page.getByText("DECA PYQ 2025")).toBeVisible();

  // 4. Syllabus extraction + weighted gap analysis
  await openDashboardSection(page, "Syllabus Analyzer");
  await expect(page.getByText("Select Notes PDFs to Compare")).toBeVisible();
  await page.getByLabel(/DECA Lecture Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText(/Weighted Coverage/i).first()).toBeVisible();
  await snap("02-weighted-coverage.jpg", "Weighted Syllabus Coverage Report");

  // 5. PYQ analysis (both papers)
  await openDashboardSection(page, "PYQ Analyzer");
  await expect(page.getByText("Select PYQ PDFs")).toBeVisible();
  await page.getByLabel(/DECA PYQ 2024/i).check();
  await page.getByLabel(/DECA PYQ 2025/i).check();
  await page.getByRole("button", { name: /Analyze Selected Papers/i }).click();
  await expect(page.getByText(/Historical Exam Analytics/i)).toBeVisible();
  await snap("03-pyq-analysis.jpg", "PYQ Analysis Report (2 Papers)");

  // 6. Real Quiz #1 & #2 + Weakness verification
  await openDashboardSection(page, "Practice & Quizzes");
  await expect(page.locator("#quiz-topic")).toBeVisible();
  await page.locator("#quiz-topic").fill("RAM - Static and Dynamic");
  await expect(page.locator("#quiz-topic")).toHaveValue("RAM - Static and Dynamic");
  await page.locator("#quiz-count").fill("3");
  await page.getByRole("button", { name: /^Start Quiz$/i }).click();
  await expect(page.getByRole("button", { name: /Submit Quiz/i })).toBeVisible();
  await snap("04-quiz-active.jpg", "Active Quiz Questions (RAM - Static and Dynamic)");

  // Answer every question visible and submit
  const questionBlocks = page.locator("div.space-y-3").filter({ has: page.locator("button.rounded-lg.border") });
  const qCount = await questionBlocks.count();
  for (let i = 0; i < Math.max(1, qCount); i++) {
    const opt = questionBlocks.nth(i).locator("button.rounded-lg.border").first();
    if (await opt.isVisible().catch(() => false)) await opt.click();
  }
  await page.getByRole("button", { name: /Submit Quiz/i }).click();
  await expect(page.getByText(/Score:/i).first()).toBeVisible();
  await snap("05-quiz-submitted.jpg", "Submitted Quiz Results & Explanations");

  // Capture Weakness Panel visible below or in tab
  const weaknessHeading = page.getByText(/Adaptive Weakness Detection|Weakness/i).first();
  if (await weaknessHeading.isVisible().catch(() => false)) {
    await weaknessHeading.scrollIntoViewIfNeeded();
    await snap("06-weakness-status.jpg", "Weakness Detection Status");
  }

  // Second quiz attempt on Gray Code for trend chart (>= 2 attempts)
  await page.locator("#quiz-topic").fill("Gray Code Conversion");
  await expect(page.locator("#quiz-topic")).toHaveValue("Gray Code Conversion");
  await page.locator("#quiz-count").fill("2");
  await page.getByRole("button", { name: /^Start Quiz$/i }).click();
  await expect(page.getByRole("button", { name: /Submit Quiz/i })).toBeVisible();
  const opt2 = page.locator("button.rounded-lg.border").first();
  if (await opt2.isVisible().catch(() => false)) await opt2.click();
  await page.getByRole("button", { name: /Submit Quiz/i }).click();
  await expect(page.getByText(/Score:/i).first()).toBeVisible();
  await snap("07-quiz-attempt-2.jpg", "Second Quiz Attempt Results (Gray Code)");

  // 7. Real AI Viva (correct paraphrase + incorrect answer)
  await openDashboardSection(page, "AI Viva");
  const vivaTopic = page.locator('input[placeholder="Topic (e.g. BCNF)"]');
  await expect(vivaTopic).toBeVisible();
  await vivaTopic.fill("RAM - Static and Dynamic");
  await expect(vivaTopic).toHaveValue("RAM - Static and Dynamic");
  await page.getByRole("button", { name: /^Start Viva$/i }).click();
  await expect(page.locator("textarea")).toBeVisible();
  await page
    .locator("textarea")
    .fill(
      "SRAM uses bistable flip-flop latches so it retains data while powered without refresh cycles and is faster and more expensive. DRAM stores charge in leaking capacitors so it needs periodic refreshing and is slower and cheaper per bit."
    );
  await page.getByRole("button", { name: /Submit Answer/i }).click();
  await expect(page.getByText(/\/10/).first()).toBeVisible();
  await snap("08-viva-correct.jpg", "AI Viva Graded Correct Paraphrase");

  const nextVivaArea = page.locator("textarea");
  if (await nextVivaArea.isVisible().catch(() => false)) {
    await nextVivaArea.fill("SRAM is permanent magnetic disk storage and never uses electricity.");
    await page.getByRole("button", { name: /Submit Answer/i }).click();
    await expect(page.getByText(/\/10/).nth(1)).toBeVisible();
    await snap("09-viva-incorrect.jpg", "AI Viva Graded Incorrect Answer");
  }

  // 8. Real Smart Revision (auto-generate, reveal, review)
  await openDashboardSection(page, "Smart Revision");
  const revTopic = page.locator('input[placeholder="Topic (e.g. BCNF)"]');
  await expect(revTopic).toBeVisible();
  await revTopic.fill("RAM - Static and Dynamic");
  await page.getByRole("button", { name: /Auto-Generate/i }).click();
  await expect(page.getByRole("button", { name: /Reveal Answer|Show Answer/i }).first()).toBeVisible();
  await page.getByRole("button", { name: /Reveal Answer|Show Answer/i }).first().click();
  await snap("10-flashcard-revealed.jpg", "Smart Revision Revealed Flashcard");
  const goodBtn = page.getByRole("button", { name: /^Good$/i }).first();
  if (await goodBtn.isVisible().catch(() => false)) {
    await goodBtn.click();
    await page.waitForTimeout(500);
    await snap("11-flashcard-reviewed.jpg", "Smart Revision Reviewed & Scheduled");
  }

  // 9. Real Study Planner (dynamic future date, generate, complete task via checkbox, persist across reload)
  await openDashboardSection(page, "Study Planner");
  const examDate = getLocalFutureDateIso(10); // > 7 days so Survival Mode is not auto-activated
  await page.locator("#planner-exam-date").fill(examDate);
  await expect(page.locator("#planner-exam-date")).toHaveValue(examDate);
  await page.locator("#planner-daily-hours").fill("3");
  await page.getByRole("button", { name: /Generate Study Plan/i }).click();
  await expect(page.getByText(/0\/\d+ completed \(0%\)/)).toBeVisible();
  await expect(page.getByText(/High|Medium|Low/).first()).toBeVisible();
  await snap("12-planner-generated.jpg", "Generated Study Plan");

  // Strictly click the first scheduled task checkbox and verify API + state + reload persistence
  const planSection = page.locator("section").filter({ hasText: /Reschedule Missed Tasks/ });
  const taskCheckbox = planSection.locator("input[type='checkbox']").first();
  await expect(taskCheckbox).toBeVisible();
  await expect(taskCheckbox).not.toBeChecked();
  const patchPromise = page.waitForResponse(
    (res) => res.url().includes("/api/planner/tasks/") && res.request().method() === "PATCH"
  );
  await taskCheckbox.click();
  const patchRes = await patchPromise;
  expect(patchRes.status()).toBe(200);
  await expect(taskCheckbox).toBeChecked();
  await expect(page.getByText(/1\/\d+ completed \([1-9]\d*%\)/)).toBeVisible();
  await snap("13-planner-completed.jpg", "Completed Study Planner Task (1 completed)");

  // Reload and verify completed task persists!
  await page.reload();
  await expect(page.getByText(/1\/\d+ completed \([1-9]\d*%\)/)).toBeVisible();
  const persistedCheckbox = page.locator("section").filter({ hasText: /Reschedule Missed Tasks/ }).locator("input[type='checkbox']").first();
  await expect(persistedCheckbox).toBeChecked();

  // 10. Populated Dashboard (Light + Dark + Matching Progress + Fully Visible SVG Trend Chart)
  await openDashboardSection(page, "Dashboard");
  await expect(page.getByText(/Weighted Syllabus Coverage/i).first()).toBeVisible();
  await expect(page.getByText(/[1-9]\d*%/)).not.toHaveCount(0);
  const trendChart = page.getByRole("img", { name: /Quiz accuracy trend across 2 attempts/i });
  await expect(trendChart).toBeVisible();
  await snap("14-dashboard-populated-light.jpg", "Populated Dashboard (Light) with Matching Progress");
  await trendChart.scrollIntoViewIfNeeded();
  await snap("14b-dashboard-trend-graph.jpg", "Quiz Accuracy Trend Graph");
  await page.getByRole("switch").first().click();
  await page.waitForTimeout(400);
  await snap("15-dashboard-populated-dark.jpg", "Populated Dashboard (Dark)");
  await page.getByRole("switch").first().click();
  await page.waitForTimeout(300);

  // 11. AI Mentor targeted offline response (no Gemini consent)
  await openDashboardSection(page, "AI Mentor");
  const mentorBox = page.locator("textarea").first();
  await expect(mentorBox).toBeVisible();
  await mentorBox.fill(
    "Explain SRAM vs DRAM from my uploaded lecture notes. Include their storage mechanism, refresh requirements, speed, cost and typical applications."
  );
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Local|Offline|Fallback|SRAM/i).first()).toBeVisible();
  await page.waitForTimeout(1600);
  await snap("16-mentor-targeted.jpg", "AI Mentor Targeted Offline Response");

  if (evidenceDir) {
    fs.writeFileSync(path.join(evidenceDir, "manifest.json"), JSON.stringify(shots, null, 2));
  }
});
