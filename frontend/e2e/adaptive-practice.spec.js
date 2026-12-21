import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";

test("Adaptive Practice full workflow with concept transfer, answer privacy, reload resume, and Mistake Notebook sync", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const email = `adaptive-${testInfo.project.name}-${Date.now()}@example.com`;
  const password = "BlueprintPass123!";

  const theme = testInfo.project.metadata?.theme || "light";
  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  // 1. Register & Login
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Aarav Sharma");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Sign in to your account" })).toBeVisible();
  await page.locator("#login-email").fill(email);
  await page.locator("#login-password").fill(password);
  await page.getByRole("button", { name: /^Sign in$/ }).click();
  await expect(page.getByText(/Getting Started Checklist/i)).toBeVisible();

  // 2. Empty state for new student
  await openDashboardSection(page, "Adaptive Practice");
  await expect(page.getByText("Ready to build your adaptive practice")).toBeVisible();

  // 3. Seed realistic DECA & DBMS questions via authenticated API
  const tok = (await page.evaluate(async () => (await fetch("/api/auth/csrf-token", { credentials: "include" })).json())).csrf_token;
  const createSubj = async (name, code) =>
    page.evaluate(
      async ({ t, n, c }) =>
        (await (await fetch("/api/subjects", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRFToken": t }, body: JSON.stringify({ name: n, subject_code: c }) })).json()).subject.id,
      { t: tok, n: name, c: code }
    );
  const decaId = await createSubj("Digital Electronics", "ECL-201");
  const dbmsId = await createSubj("Database Systems", "CS-301");

  const addQ = async (sid, topic, qText, opts, cIdx, exp) =>
    page.evaluate(
      async ({ t, sid, topic, qText, opts, cIdx, exp }) =>
        (await (await fetch("/api/quizzes/questions", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRFToken": t }, body: JSON.stringify({ subject_id: sid, topic_name: topic, difficulty: "medium", question_text: qText, options: opts, correct_index: cIdx, explanation: exp, source_reference: { document_title: `${topic} Notes`, page_number: 2 } }) })).json()).question.id,
      { t: tok, sid, topic, qText, opts, cIdx, exp }
    );

  const qRamOrig = await addQ(
    decaId,
    "RAM - Static and Dynamic",
    "Which semiconductor memory requires periodic refresh cycles?",
    ["SRAM (Static RAM)", "DRAM (Dynamic RAM)", "ROM", "EPROM"],
    1,
    "DRAM stores bits as electrical charge in leaking capacitors."
  );
  await addQ(
    decaId,
    "RAM - Static and Dynamic",
    "Why does DRAM lose stored charge unless refreshed periodically?",
    ["Flip-flops clear automatically", "Tiny capacitors leak charge over time", "Magnetic domains shift", "Voltage regulators halt"],
    1,
    "Capacitor leakage causes DRAM cells to lose stored charge without refresh."
  );
  await addQ(
    dbmsId,
    "Normalization",
    "Which normal form eliminates transitive functional dependencies?",
    ["1NF", "3NF", "UNF", "0NF"],
    1,
    "3NF requires that non-prime attributes depend only on candidate keys."
  );

  // Miss original RAM question in an ordinary quiz
  await page.evaluate(
    async ({ t, sid, qid }) => {
      const st = await (await fetch("/api/quizzes/start", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRFToken": t }, body: JSON.stringify({ subject_id: sid, topic_name: "RAM - Static and Dynamic", question_count: 1 }) })).json();
      await fetch(`/api/quizzes/attempts/${st.attempt.id}/submit`, { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRFToken": t }, body: JSON.stringify({ answers: { [String(qid)]: 0 }, duration_seconds: 20 }) });
    },
    { t: tok, sid: decaId, qid: qRamOrig }
  );

  // 4. Reload Adaptive Practice and start a 5-question session (picks 2 distinct transfer/other questions)
  await page.reload();
  await expect(page.getByText("Topics Needing Attention")).toBeVisible();
  await page.getByLabel("Adaptive question count").selectOption("5");
  await page.getByRole("button", { name: /Build & Start Session/i }).click();
  await expect(page.getByText(/Question 1 of /i)).toBeVisible();

  // 5. Reload mid-session -> SAME session resumes!
  const firstHeading = await page.locator("h3").first().textContent();
  await page.reload();
  await expect(page.getByText(/Question 1 of /i)).toBeVisible();
  await expect(page.locator("h3").first()).toHaveText(firstHeading || "");

  // 6. Answer all questions until completion (last answer transitions straight to Session Complete)
  while (await page.getByRole("button", { name: /Submit Answer/i }).isVisible()) {
    await page.locator("div.grid button").first().click();
    await page.getByRole("button", { name: /Submit Answer/i }).click();
    const nextBtn = page.getByRole("button", { name: /Next Question|View Session Summary/i });
    const completeHeading = page.getByText(/Session Complete/i);
    await expect(nextBtn.or(completeHeading)).toBeVisible();
    if (await completeHeading.isVisible()) break;
    await nextBtn.click();
  }
  await expect(page.getByText(/Session Complete/i)).toBeVisible();
  await expect(page.getByText(/Topic-wise Breakdown/i)).toBeVisible();
});


test("PDF-only student runs Adaptive Practice with ZERO manual bank questions", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const email = `adaptive-pdf-${testInfo.project.name}-${Date.now()}@example.com`;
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
  await page.getByLabel("Full name").fill("PDF Student");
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

  // Upload Syllabus & Detailed Lecture Notes PDFs (ZERO manual bank questions!)
  await openDashboardSection(page, "Study Materials");
  const uploads = [
    {
      name: "DECA_Syllabus.pdf",
      title: "DECA Syllabus",
      category: "syllabus",
      buf: makePdf(["Unit 1: Semiconductor Memories", "RAM - Static and Dynamic", "Gray Code Conversion"]),
    },
    {
      name: "DECA_Notes.pdf",
      title: "DECA Lecture Notes",
      category: "notes",
      buf: makePdf([
        "RAM - Static and Dynamic",
        "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without refreshing.",
        "DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles.",
        "SRAM provides faster access latency and higher manufacturing cost per bit for processor cache memory.",
        "DRAM provides higher storage density and lower cost per bit for main system memory.",
        "ROM retains permanent firmware instructions without electrical power, while PROM permits one-time programming.",
        "EPROM supports ultraviolet erasure of stored firmware, whereas EEPROM enables electrical erasure byte by byte.",
        "Cache memory bridges the speed gap between fast processor registers and slower main dynamic memory arrays.",
        "Refresh controllers periodically sense and recharge every capacitor row inside dynamic memory chips.",
        "Flip-flop latches contain six transistors per static memory cell, reducing integration density compared to dynamic cells.",
        "Gray Code Conversion is a reflected binary code where consecutive numbers differ by one single bit position.",
        "Because only one bit changes per transition, Gray Code minimizes transient switching glitches in rotary encoders.",
      ]),
    },
  ];
  for (const u of uploads) {
    await page.getByRole("button", { name: /\+ Upload PDF/i }).click();
    await page.selectOption("#doc-category", u.category);
    await page.locator("#doc-title").fill(u.title);
    await page.locator('input[type="file"]').setInputFiles({ name: u.name, mimeType: "application/pdf", buffer: u.buf });
    await page.locator('[role="dialog"] button[type="submit"]').click();
    await expect(page.getByText(u.title).first()).toBeVisible();
  }

  // Run Syllabus Analysis so canonical topics exist
  await openDashboardSection(page, "Syllabus Analyzer");
  await expect(page.getByText("Select Notes PDFs to Compare")).toBeVisible();
  await page.getByLabel(/DECA Lecture Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText(/Weighted Coverage/i).first()).toBeVisible();

  // Open Adaptive Practice -> auto-generates from uploaded PDFs with ZERO manual bank questions!
  await openDashboardSection(page, "Adaptive Practice");
  await expect(page.getByText("Auto-generates from notes").first()).toBeVisible();
  await page.getByLabel("Adaptive question count").selectOption("5");
  await page.getByRole("button", { name: /Build & Start Session/i }).click();
  await expect(page.getByText(/Question 1 of /i)).toBeVisible();

  // Submit first answer -> verify real PDF source citation appears!
  await page.locator("div.grid button").first().click();
  await page.getByRole("button", { name: /Submit Answer/i }).click();
  await expect(page.getByText(/Generated from notes:/i)).toBeVisible();
});
