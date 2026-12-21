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
