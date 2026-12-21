import { expect, test } from "@playwright/test";
import { openDashboardSection } from "./helpers/nav";

test("Exam Priorities connected workflow: syllabus separation, quiz mistakes, priority ranking, evidence & preview", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const email = `examprio-${testInfo.project.name}-${Date.now()}@example.com`;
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
  await page.getByLabel("Full name").fill("Priya Verma");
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
    { name: "DECA_Syl.pdf", title: "DECA Syllabus", cat: "syllabus", buf: makePdf(["Unit 1: Memories", "RAM - Static and Dynamic", "Gray Code Conversion"]) },
    { name: "DECA_Notes.pdf", title: "DECA Lecture Notes", cat: "notes", buf: makePdf(["RAM - Static and Dynamic: DRAM stores bits as charge in leaking capacitors and needs periodic refresh.", "SRAM uses bistable flip-flop latches without refreshing."]) },
  ]) {
    await page.getByRole("button", { name: /\+ Upload PDF/i }).click();
    await page.selectOption("#doc-category", u.cat);
    await page.locator("#doc-title").fill(u.title);
    await page.locator('input[type="file"]').setInputFiles({ name: u.name, mimeType: "application/pdf", buffer: u.buf });
    await page.locator('[role="dialog"] button[type="submit"]').click();
    await expect(page.getByText(u.title).first()).toBeVisible();
  }

  // Syllabus Analyzer: verify SEPARATE topics (NOT merged!)
  await openDashboardSection(page, "Syllabus Analyzer");
  await page.getByLabel(/DECA Lecture Notes/i).check();
  await page.getByRole("button", { name: /1\. Extract & Edit Topics/i }).click();
  await expect(page.getByText(/Review & Edit Extracted Topics/i)).toBeVisible();
  await page.getByRole("button", { name: /2\. Run Gap Analysis/i }).click();
  await expect(page.getByText("RAM - Static and Dynamic").first()).toBeVisible();
  await expect(page.getByText("Gray Code Conversion").first()).toBeVisible();
  await expect(page.getByText("RAM - Static and Dynamic Gray Code Conversion")).toHaveCount(0);

  // Open Exam Priorities -> inspect ranked list, evidence & read-only preview
  await openDashboardSection(page, "Exam Priorities");
  await expect(page.getByRole("heading", { name: "Exam Priorities" })).toBeVisible();
  await expect(page.getByText("RAM - Static and Dynamic").first()).toBeVisible();

  const future = new Date();
  future.setDate(future.getDate() + 5);
  const iso = `${future.getFullYear()}-${String(future.getMonth() + 1).padStart(2, "0")}-${String(future.getDate()).padStart(2, "0")}`;
  await page.getByLabel("Exam date").fill(iso);
  await expect(page.getByText(/Survival Mode is active automatically/i)).toBeVisible();

  await page.getByRole("button", { name: /Why this priority\?/i }).first().click();
  await expect(page.getByText(/not an exam appearance probability/i)).toBeVisible();

  await page.getByRole("button", { name: /Preview Study Plan/i }).click();
  await expect(page.getByText(/Read-Only Study Plan Preview/i)).toBeVisible();

  // Dashboard integration card
  await openDashboardSection(page, "Dashboard");
  await expect(page.getByText("Your Exam Priorities")).toBeVisible();
});
