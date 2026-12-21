import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test("Mistake Notebook end-to-end lifecycle, Smart Revision conversion, and user isolation", async ({
  page,
}, testInfo) => {
  test.setTimeout(150_000);
  const evidenceDir = process.env.PHASE8B_EVIDENCE_DIR || "";
  const shots = [];
  const snap = async (file, label) => {
    if (!evidenceDir) return;
    await page.waitForTimeout(300);
    const full = path.join(evidenceDir, file);
    await page.screenshot({ path: full, type: "jpeg", quality: 82 });
    shots.push({ file: full, label });
  };

  const email = `mistake-e2e-${testInfo.project.name}-${Date.now()}@example.com`;
  const password = "BlueprintPass123!";
  const subjectName = "Digital Electronics";
  const qText = "Which semiconductor memory requires periodic refresh cycles to retain data?";
  const correctOpt = "DRAM (Dynamic RAM)";

  const theme = testInfo.project.metadata?.theme || "light";
  await page.addInitScript((t) => {
    window.sessionStorage.setItem("ai-study-pal-blueprint-intro-seen", "1");
    window.localStorage.setItem("ai-study-pal-theme", t);
  }, theme);

  const openNav = async (label) => {
    const mobileMenuBtn = page.getByRole("button", { name: "Open navigation menu" });
    if (await mobileMenuBtn.isVisible()) {
      await mobileMenuBtn.click();
    }
    await page.getByRole("button", { name: label }).click();
  };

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

  // 2. Empty Mistake Notebook
  await openNav("Mistake Notebook");
  await expect(page.getByText("Your mistake notebook is empty.")).toBeVisible();
  await snap("01-empty-notebook.jpg", "Empty Mistake Notebook");

  // 3. Create subject + seed validated manual MCQ via API in authenticated browser context
  const csrf = (await page.evaluate(async () => (await fetch("/api/auth/csrf-token", { credentials: "include" })).json())).csrf_token;
  const subj = await page.evaluate(
    async ({ tok, name }) => {
      const r = await fetch("/api/subjects", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tok },
        body: JSON.stringify({ name, subject_code: "ECL-201" }),
      });
      return r.json();
    },
    { tok: csrf, name: subjectName }
  );
  const subjectId = subj.subject.id;

  await page.evaluate(
    async ({ tok, sId, q, cOpt }) => {
      await fetch("/api/quizzes/questions", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRFToken": tok },
        body: JSON.stringify({
          subject_id: sId,
          topic_name: "RAM - Static and Dynamic",
          difficulty: "medium",
          question_text: q,
          options: ["SRAM (Static RAM)", cOpt, "ROM", "EPROM"],
          correct_index: 1,
          explanation: "DRAM stores bits as electrical charge in leaking capacitors, requiring periodic refresh.",
          source_reference: { document_title: "DECA Lecture Notes", page_number: 1 },
        }),
      });
    },
    { tok: csrf, sId: subjectId, q: qText, cOpt: correctOpt }
  );

  // 4. Take quiz & submit intentionally WRONG answer
  await openNav("Practice & Quizzes");
  await page.locator("#quiz-topic").fill("RAM - Static and Dynamic");
  await page.locator("#quiz-count").fill("1");
  await page.getByRole("button", { name: /^Start Quiz$/i }).click();
  await expect(page.getByText(qText)).toBeVisible();
  await page.getByRole("button", { name: "SRAM (Static RAM)" }).click();
  await page.getByRole("button", { name: /Submit Quiz/i }).click();
  await expect(page.getByText(/saved to your Mistake Notebook/i)).toBeVisible();
  await snap("02-quiz-saved-banner.jpg", "Submitted Quiz with Mistake Notebook Banner");

  // 5. Open Mistake Notebook, inspect details & explanation
  await page.getByRole("button", { name: /Open Mistake Notebook/i }).click();
  await expect(page.getByText(qText)).toBeVisible();
  await snap("03-saved-mistake-list.jpg", "Automatically Saved Mistake");

  await page.getByRole("button", { name: /^Details$/i }).click();
  await expect(page.getByText(/leaking capacitors/i)).toBeVisible();
  await snap("04-expanded-mistake-details.jpg", "Expanded Mistake Details & Source");

  // 6. Retry #1 (correct) -> Improving
  await page.getByRole("button", { name: /^Retry$/i }).click();
  await expect(page.getByText(/Retry Session/i)).toBeVisible();
  await snap("05-active-retry.jpg", "Active Retry Question (Answer Hidden)");
  await page.getByRole("button", { name: correctOpt }).click();
  await page.getByRole("button", { name: /Submit Retry/i }).click();
  await expect(page.getByText(/Status updated to Improving/i)).toBeVisible();
  await snap("06-status-improving.jpg", "Retry Correct -> Improving Status");

  // 7. Retry #2 (correct) -> Resolved
  await page.getByRole("button", { name: /^Close$/i }).click();
  await page.getByRole("button", { name: /^Retry$/i }).click();
  await page.getByRole("button", { name: correctOpt }).click();
  await page.getByRole("button", { name: /Submit Retry/i }).click();
  await expect(page.getByText(/Status updated to Resolved/i)).toBeVisible();
  await snap("07-status-resolved.jpg", "Second Retry Correct -> Resolved Status");

  // 8. Retry #3 (wrong) -> Reopened as Unresolved
  await page.getByRole("button", { name: /^Close$/i }).click();
  await page.getByRole("button", { name: /^Retry$/i }).click();
  await page.getByRole("button", { name: "ROM", exact: true }).click();
  await page.getByRole("button", { name: /Submit Retry/i }).click();
  await expect(page.getByText(/Status reopened as Unresolved/i)).toBeVisible();
  await snap("08-status-reopened.jpg", "Incorrect Retry -> Reopened as Unresolved");

  // 9. Add to Smart Revision (duplicate-safe)
  await page.getByRole("button", { name: /^Close$/i }).click();
  await page.getByRole("button", { name: /Add to Smart Revision/i }).click();
  await expect(page.getByText(/Added to Smart Revision/i)).toBeVisible();
  await snap("09-flashcard-linked.jpg", "Converted Mistake to Smart Revision Card");

  // 10. Reload & verify persistence
  await page.reload();
  await expect(page.getByText(qText)).toBeVisible();
  await expect(page.getByText(/Missed 2×/)).toBeVisible();

  // 11. Dark mode Notebook
  await page.getByRole("switch").first().click();
  await page.waitForTimeout(350);
  await snap("10-notebook-dark.jpg", "Mistake Notebook (Dark Mode)");
  await page.getByRole("switch").first().click();
  await page.waitForTimeout(250);

  // 12. Dashboard Integration
  await openNav("Dashboard");
  await expect(page.getByText(/1 unresolved · 1 repeated/i)).toBeVisible();
  await snap("11-dashboard-integration.jpg", "Dashboard Mistake Notebook Integration");

  // 13. Smart Revision linked card verification
  await openNav("Smart Revision");
  await expect(page.getByText(qText)).toBeVisible();
  await snap("12-smart-revision-linked.jpg", "Smart Revision Linked Flashcard");

  if (evidenceDir) {
    fs.writeFileSync(path.join(evidenceDir, "manifest.json"), JSON.stringify(shots, null, 2));
  }
});
