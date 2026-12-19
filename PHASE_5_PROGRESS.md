# Phase 5 Progress — Personalized AI Academic Mentor

- **Branch:** `feature/ai-mentor`
- **Baseline:** `feature/neural-embeddings` (`c6504b0`)
- **Database safety:** Personal PostgreSQL (`ai_study_pal_v2`) must NOT be modified or migrated during development.

## Checklist

- [x] **Step 0 — Safety & checkpoints**: Verified branch/HEAD, created `feature/ai-mentor`, initialized `PHASE_5_PROGRESS.md`.
- [ ] **Step 1 — Gemini Integration**: Upgrade to official `google-genai` SDK, configurable free-tier Flash model (`GEMINI_MODEL`), error handling (invalid key, unavailable model, timeout, rate limit, quota), minimal synthetic connectivity test.
- [ ] **Step 2 — RAG & Personalized Context**: Reuse ONNX MiniLM embeddings for relevant document chunks with page citations, plus authenticated user/subject-isolated syllabus, PYQ, quiz, weakness, planner, and revision context. Enforce consent, disclose shared context, defend against prompt injection, separate grounded vs general AI knowledge.
- [ ] **Step 3 — Conversation Backend**: PostgreSQL models (`MentorConversation`, `MentorMessage`, `MentorUsage`), Flask-Migrate migration (not applied to personal DB), CRUD + follow-up + streaming SSE + stop/abort + retry + per-user daily quota & project-wide budget.
- [ ] **Step 4 — Premium Chatbot Interface**: Sidebar "AI Mentor" section matching glassmorphism dark/light themes & motion system, desktop collapsible history + mobile drawer, streaming text, safe markdown + code copy + KaTeX math + clickable PDF page citations, auto-expanding composer (Enter/Shift+Enter), stop/retry/copy, starter prompts.
- [ ] **Step 5 — Personalized Academic Intelligence**: English / Hindi / Hinglish mentoring grounded in real student data; never fabricates performance, exam dates, marks, or coverage; never mutates study plans or records without explicit confirmation.
- [ ] **Step 6 — Free Tier & Privacy Protection**: Configurable daily user limit (default 10), configurable project-wide request budget, input/output token caps, local extractive fallback with clear labeling when Gemini unavailable or unconsented.
- [ ] **Step 7 — Verification**: Backend tests (mocked Gemini, ownership, consent, isolation, retrieval, streaming, quota, failures), frontend lint/Vitest/build, Playwright workflows, screenshots.
- [ ] **Step 8 — Final Documentation**: Update `README.md`, `DEVELOPMENT_PROGRESS.md`, `PHASE_5_PROGRESS.md`.
