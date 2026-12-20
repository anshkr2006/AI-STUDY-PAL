import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

function syntheticPdf(lines) {
  const stream = "BT /F1 12 Tf 72 740 Td " + lines.map((line, index) =>
    `${index ? "0 -18 Td " : ""}(${line.replace(/[()\\]/g, "\\$&")}) Tj`
  ).join("\n") + " ET";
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
  pdf += offsets.slice(1).map(offset => `${String(offset).padStart(10, "0")} 00000 n \n`).join("");
  pdf += `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
  return Buffer.from(pdf);
}

async function api(page, method, path, data) {
  const csrf = await page.request.get("/api/auth/csrf-token");
  expect(csrf.ok()).toBeTruthy();
  return page.request.fetch(path, {
    method, data, headers: { "X-CSRFToken": (await csrf.json()).csrf_token },
  });
}
async function upload(page, category, title, lines) {
  await page.getByRole("button", { name: /Upload PDF/ }).click();
  await page.getByLabel("Document Type").selectOption(category);
  await page.getByLabel("Document Title").fill(title);
  await page.locator('input[type="file"]').setInputFiles({
    name: `${category}.pdf`, mimeType: "application/pdf", buffer: syntheticPdf(lines),
  });
  const response = page.waitForResponse(r => r.url().endsWith("/api/documents") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Upload & Extract" }).click();
  expect((await response).status()).toBe(201);
  await expect(page.getByText(title, { exact: true }).first()).toBeVisible();
}

test("full academic workflow persists across fresh page loads", async ({ page }, testInfo) => {
  const theme = testInfo.project.metadata.theme;
  const email = `e2e-${randomUUID()}@example.test`;
  const password = "Password123!";
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => route.request().url().startsWith("http://127.0.0.1:5188/")
    ? route.continue() : route.abort());
  await page.addInitScript(theme => {
    if (!localStorage.getItem("ai-study-pal-theme")) {
      localStorage.setItem("ai-study-pal-theme", theme);
    }
  }, theme);

  await test.step("registration, login and subject CRUD", async () => {
    await page.goto("/signup");
    await page.getByLabel("Full name").fill("E2E Student");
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
    await page.goto("/dashboard/subjects");
    for (const name of ["DBMS", "Disposable subject"]) {
      await page.getByRole("button", { name: "Add Subject" }).click();
      await page.getByLabel("Subject Name").fill(name);
      await page.getByRole("button", { name: "Create Subject" }).click();
      await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
    }
    await page.getByRole("button", { name: "Edit DBMS" }).click();
    await page.getByLabel("Subject Code").fill("CS401");
    await page.getByRole("button", { name: "Save Changes" }).click();
    await expect(page.getByText("CS401", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Delete Disposable subject" }).click();
    await page.getByRole("button", { name: "Delete Subject", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Disposable subject" })).toHaveCount(0);
  });
  const subject = (await (await page.request.get("/api/subjects")).json()).subjects[0];

  await test.step("PDF uploads, syllabus and PYQ analysis", async () => {
    await page.goto("/dashboard/materials");
    await upload(page, "syllabus", "Database syllabus", ["Unit 1: Database Design", "Normalization, BCNF"]);
    await upload(page, "notes", "Database notes", [
      "Normalization reduces redundancy in database tables and prevents update anomalies.",
      "BCNF requires every determinant to be a superkey.",
      "Normalization organizes relations using functional dependencies.",
    ]);
    await upload(page, "pyq", "2025 database exam", ["2025", "Q1. Explain normalization. (5 marks)", "Q2. Define BCNF. (5 marks)"]);
    await page.reload();
    await expect(page.getByText("Database notes", { exact: true }).first()).toBeVisible();
    await page.goto("/dashboard/syllabus");
    await page.getByRole("button", { name: /Extract & Edit Topics/ }).click();
    await expect(page.locator('input[value="Normalization"]')).toBeVisible();
    await page.getByRole("checkbox", { name: "Database notes" }).check();
    await page.getByRole("button", { name: /Run Gap Analysis/ }).click();
    await expect(page.getByRole("heading", { name: /Weighted Coverage/ })).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Saved Gap Analyses" })).toBeVisible();
    await page.goto("/dashboard/pyq");
    await page.getByRole("checkbox", { name: /2025 database exam/ }).check();
    await page.getByRole("button", { name: "Analyze Selected Papers" }).click();
    await expect(page.getByText(/Historical Exam Analytics/)).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Saved PYQ Analyses" })).toBeVisible();
  });
  await test.step("quiz, planner, Viva and revision", async () => {
    const manual = await api(page, "POST", "/api/quizzes/questions", {
      subject_id: subject.id, topic_name: "Normalization", difficulty: "medium",
      question_text: "What does normalization reduce?",
      options: ["Redundancy", "Security", "Network speed", "Screen resolution"], correct_index: 0,
      explanation: "Normalization reduces redundancy.",
    });
    expect(manual.status()).toBe(201);
    await page.goto("/dashboard/quizzes");
    await page.getByPlaceholder("e.g. Normalization").fill("Normalization");
    await page.locator("#quiz-count").fill("1");
    await page.getByRole("button", { name: "Start Quiz" }).click();
    await page.getByRole("button", { name: /Redundancy/ }).click();
    await page.getByRole("button", { name: "Submit Quiz" }).click();
    await expect(page.getByText(/Normalization reduces redundancy\./)).toBeVisible();
    await page.reload();
    await expect(page.getByText("DBMS: Normalization", { exact: true })).toBeVisible();

    await page.goto("/dashboard/planner");
    await page.getByLabel("Plan Title").fill("E2E plan");
    await page.getByLabel("Exam date").fill(new Date().toISOString().slice(0, 10));
    await page.getByLabel("Daily study hours").fill("0.5");
    await page.getByRole("checkbox", { name: "DBMS", exact: true }).check();
    await page.getByRole("button", { name: "Generate Study Plan" }).click();
    await expect(page.getByRole("heading", { name: "E2E plan" })).toBeVisible();
    await expect(page.getByText(/topics unscheduled/)).toBeVisible();
    await page.getByRole("button", { name: "Reschedule Missed Tasks" }).click();
    await expect(page.getByText("Pending tasks rescheduled from today.")).toBeVisible();
    await page.reload();
    await expect(page.getByText(/E2E plan \(/)).toBeVisible();

    await page.goto("/dashboard/viva");
    await page.getByPlaceholder("Topic (e.g. BCNF)").fill("Normalization");
    await page.getByRole("button", { name: "Start Viva" }).click();
    await page.getByPlaceholder("Type your explanation clearly...").fill("Normalization reduces redundancy in database tables and prevents update anomalies.");
    await page.getByRole("button", { name: "Submit Answer" }).click();
    await expect(page.getByText(/heuristic evidence-alignment estimate/)).toBeVisible();
    await page.getByRole("button", { name: "Finish & View Report" }).click();
    await expect(page.getByText(/Final Score:/)).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Viva History" })).toBeVisible();

    await page.goto("/dashboard/revision");
    await page.getByPlaceholder("Topic (e.g. BCNF)").fill("BCNF");
    await page.getByPlaceholder("Front prompt / question").fill("What must every determinant be?");
    await page.getByPlaceholder("Back answer / key concept").fill("A superkey");
    await page.getByRole("button", { name: "Add Card" }).click();
    await page.getByRole("button", { name: "Show Answer" }).click();
    await expect(page.getByText("A superkey", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Good", exact: true }).click();
    await expect(page.getByText(/Reviewed! Next review scheduled/)).toBeVisible();
    await page.reload();
    await expect(page.getByText(/What must every determinant be\?/)).toBeVisible();
  });

  await test.step("preferences, consent revocation, dashboard metrics and logout", async () => {
    const ask = () => api(page, "POST", "/api/ai/ask", {
      subject_id: subject.id, query: "Normalization", use_external_ai: true, external_consent: true,
    });
    expect((await ask()).status()).toBe(403);
    await page.goto("/dashboard/settings");
    await page.getByLabel("Default Daily Study Hours").fill("3");
    await page.getByText(/I explicitly consent/).click();
    await expect(page.getByRole("checkbox", { name: /I explicitly consent/ })).toBeChecked();
    await page.getByRole("button", { name: "Save Preferences" }).click();
    await expect(page.getByText(/Study preferences saved/)).toBeVisible();
    expect((await (await ask()).json()).provider_used).toBe("gemini");
    await page.reload();
    await expect(page.getByLabel("Default Daily Study Hours")).toHaveValue("3");
    const otherTheme = theme === "dark" ? "light" : "dark";
    await page.getByRole("button", { name: otherTheme === "light" ? "Light Theme" : "Dark Theme (Default)" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", otherTheme);
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", otherTheme);
    await expect(page.getByRole("checkbox", { name: /I explicitly consent/ })).toBeChecked();
    await page.getByText(/I explicitly consent/).click();
    await expect(page.getByRole("checkbox", { name: /I explicitly consent/ })).not.toBeChecked();
    await page.getByRole("button", { name: "Save Preferences" }).click();
    await expect(page.getByText(/Study preferences saved/)).toBeVisible();
    expect((await ask()).status()).toBe(403);
    await page.goto("/dashboard");
    await expect(page.getByText("DBMS: Normalization", { exact: true }).first()).toBeVisible();
    const metrics = await (await page.request.get("/api/analytics/overview")).json();
    expect(metrics.totals).toMatchObject({ subjects: 1, documents: 3, quizzes_completed: 1, vivas_total: 1 });
    expect(metrics.revision_summary.total_reviews).toBe(1);
    await page.getByRole("button", { name: /Account menu for/ }).click();
    await page.getByRole("menuitem", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/);
    expect((await page.request.get("/api/auth/me")).status()).toBe(401);
    expect(errors).toEqual([]);
  });
});
