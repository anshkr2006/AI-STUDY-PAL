# AI Study Pal V2 ? Development Progress

**Active branch:** fix/core-correctness
**Phase 2 baseline:** 313b57b
**Safety backup:** backup-before-testing-infrastructure points to 313b57b. The original glass design baseline is ui-glass-redesign at b8a5f81.

## Implemented platform

The existing application includes authentication, subject CRUD, private PDF uploads and page extraction, syllabus coverage, PYQ analysis, grounded quizzes, prerequisite-based weakness detection, study planning, Viva, SM-2 revision, analytics, optional external AI and persistent preferences. The React glassmorphism interface supports dark and light themes, lazy routes and reduced-motion preferences.

Phase 1 added strict external-AI consent, capacity-limited planning with persisted unscheduled work, evidence-gated Viva, coordinated PDF/database deletion and subject-isolated analytics. Migration 15a7c9e2b401 permits unscheduled task dates and preserves same-day ordering.

## Phase 2 testing infrastructure

- A dedicated PostgreSQL 17.12 cluster was initialized locally in temporary storage. The migration test applies all historical revisions, inserts sample records at 0c49e46262ce, upgrades to 15a7c9e2b401, verifies existing rows, exercises planner persistence and verifies transactional rollback and row-lock coordination.
- Permanent Playwright configuration covers desktop and mobile Chromium in each theme with synthetic PDFs and unique accounts. It exercises registration/login/logout, subject CRUD, uploads, syllabus and PYQ analysis, quiz, planner, Viva, revision, analytics and settings/consent, with persisted state verified after reloads.
- ESLint checks frontend source and tests. Vitest and React Testing Library cover interactive controls, protected routes and API/CSRF behavior.
- CI now defines independent backend, frontend and browser jobs. PostgreSQL services use disposable test databases. A dedicated local Lighthouse command measures performance and accessibility for landing, login and authenticated dashboard using synthetic test data.
- The Framer Motion chunk warning was traced to dynamic import of its full public entry alongside static imports. A dedicated lazy feature entry removes the warning; mobile blur rendering work was reduced while keeping glass surfaces and motion behavior.

## Verified results

The final complete backend suite passed 66 tests in 26.80 seconds (63 existing plus 3 PostgreSQL integration tests). The PostgreSQL tests used an empty dedicated database and temporary upload directory. The deprecation in Alembic engine access was corrected to use the current engine property. No PostgreSQL incompatibility was observed in the tested migration, transaction and API paths.

The frontend lint command passed without warnings or errors, and all 9 component/API test cases passed. The final production build succeeded without the earlier Framer Motion chunk warning.

The four PostgreSQL-backed browser workflows passed on desktop-dark, desktop-light, mobile-dark and mobile-light, with no unexpected page errors.

Mobile Lighthouse results on the local production build:

| Page | Baseline performance | Final performance | Final accessibility |
| --- | ---: | ---: | ---: |
| Landing | 78 | 95 | 100 |
| Login | 80 | 100 | 100 |
| Authenticated dashboard | 79 | 92 | 100 |

Baseline used uncompressed assets. The final run used the same local mobile audit harness with gzip and immutable cache headers matching the new Nginx public-asset configuration. No authenticated API response is compressed by that configuration. The dashboard measurement uses an authenticated account with an empty academic workspace; the populated dashboard is exercised in E2E. Lighthouse results are lab measurements, not production traffic metrics.

## Known limitations

- Local NLP uses heuristic text similarity and estimates source alignment; full factual correctness still requires review.
- OCR requires Tesseract and optional Python OCR support.
- Rate limiting defaults to process-local memory.
- PostgreSQL tests verify an isolated cluster, not personal data. The planner migration has not been applied to the personal database during testing.
- Mobile Lighthouse performance varies with local machine load and simulated throttling. Scores above 90 were observed in the final compressed-asset run; dashboard LCP remains an opportunity for further optimization.
- Docker deployment and remote CI execution remain unverified. No push, merge or deployment was performed.

## Phase 3 academic intelligence and NLP improvements

Branch: `feature/academic-intelligence` (backup: `backup-before-academic-intelligence` at `854419f`).

- **Benchmark**: Added reproducible dev & held-out JSON datasets across DBMS, Operating Systems, Computer Networks, Digital Electronics, and Data Structures and Algorithms (`backend/benchmarks/`).
- **NLP & Syllabus Gap Analysis**: Added academic abbreviation/alias expansion and improved suffix normalization in `nlp_service.py`, plus outline/mention-only vs. explanatory prose classification, `explanation_depth`, and `coverage_reason` in `syllabus_analyzer.py`.
- **PYQ Intelligence**: Added exam-header filtering, multi-part regex support, `matched_topics`, and cross-paper repetition isolation in `pyq_analyzer.py`.
- **Quiz Generation**: Added outline-chunk skipping, evidence thresholds, and typed MCQs (`conceptual`, `application`, `comparison`, `cause_effect`) in `quiz_generator.py`.
- **AI Viva**: Added paraphrase normalization, prose-based keyword-stuffing guard, strong negation contradiction detection, `missing_concepts`, and `follow_up_question` in `viva_engine.py`.
- **Weakness Detection**: Added recency/difficulty-weighted accuracy, `consistency_score`, `confidence` (`none`/`low`/`medium`/`high`), `recommendation_reason`, and a single-answer non-mastery guard in `weakness_engine.py`.

### Verified Phase 3 held-out metrics (baseline → final)

| Module | Metric | Baseline | Final |
| --- | --- | ---: | ---: |
| Syllabus | Accuracy / Macro-F1 | `0.5000` / `0.5111` | `1.0000` / `1.0000` |
| PYQ | Extraction / Repeat F1 | `1.0000` / `0.0000` | `1.0000` / `1.0000` |
| Quiz | Case Acc / Valid MCQ | `1.0000` / `1.0000` (`[]` types) | `1.0000` / `1.0000` (`application`, `cause_effect`, `conceptual`) |
| Viva | Band Accuracy | `0.6000` (`3/5`) | `1.0000` (`5/5`) |
| Weakness | Accuracy / Macro-F1 | `0.8000` / `0.8333` | `1.0000` / `1.0000` |

*Dev split sample mistakes retained transparently:* `pyq:dev-pyq-1` transitive repeat edge `(0, 1)` bridged via cross-year question `(3)`; `viva:dev-viva-4` short partial answer scored `3.7` vs `[4.0, 8.0]`.

### Verified Phase 3 checks

- Backend `pytest`: `68 passed, 3 skipped in 23.85s` (`63` existing + `5` new Phase 3 tests; the 3 skipped are `test_postgres_integration.py` without `STUDY_PAL_TEST_POSTGRES_URL`).
- Frontend `npm run lint`: passed (`0` errors/warnings).
- Frontend `npm run test` (Vitest): `3` files, `9 passed`.
- Frontend `npm run build`: succeeded (`1.21s`).
- Playwright permanent E2E (`npx playwright test` with isolated SQLite `e2e_server.py`, Chrome + venv Python): `4 passed (6.0m)` across `desktop-dark`, `desktop-light`, `mobile-dark`, and `mobile-light`.
- Phase 3 PostgreSQL integration rerun on a fresh temporary cluster hung during background script startup and was cancelled; PostgreSQL integration tests remain unverified for Phase 3 changes (no schema or migration changes were made in Phase 3).

## Phase 3.1 academic intelligence reliability

Branch: `fix/academic-reliability` (backup: `backup-before-phase-3-1` at `a1d33d8`).

- **PostgreSQL verification**: Diagnosed prior `pg_ctl -w start` pipe inheritance hang in Windows PowerShell. Started a disposable PostgreSQL 17.12 cluster daemon on loopback port `55434` and verified all 3 integration tests pass (`3 passed in 27.81s`), then stopped and removed the temporary cluster.
- **PYQ clustering**: Replaced blind `nx.connected_components` with descending-weight direct-evidence clique clustering requiring distinct `document_id`s per cluster, preventing transitive bridging between same-paper sub-questions (`pyq_analyzer.py`).
- **AI Viva**: Added concept-precision + alias-expanded concept-recall partial credit for concise accurate answers, and tightened `_EXPLANATORY_VERB_RE` so action nouns like `toggle` do not bypass keyword-stuffing detection (`viva_engine.py`).
- **Benchmark reliability**: Fixed empty-output scoring in `evaluate_academic_intelligence.py` (nonzero `non_empty_failures` forces `valid_mcq_rate = 0.0` when `total_mcqs == 0`), added explicit `comparison_mcqs` tracking, kept `held_out_benchmark.json` unchanged, and added an independent `unseen_reliability_benchmark.json` split (`phase3_1_results.json`).

### Verified Phase 3.1 checks

- PostgreSQL integration (`test_postgres_integration.py` on isolated PG 17.12 cluster): **`3 passed in 27.81s`**.
- Backend `pytest`: **`71 passed, 3 skipped in 71.62s`** (74 total tests verified across SQLite + isolated PostgreSQL).
- Frontend `npm run lint`: passed (`0` errors/warnings).
- Frontend `npm run test` (Vitest): `3` files, `9 passed`.
- Frontend `npm run build`: succeeded (`✓ built in 1.28s`).
- 3-split benchmark (`dev`, `held_out`, `unseen_reliability`):
  - `held_out`: `1.0` across all 5 modules (`mistakes: []`).
  - `dev`: `syllabus=1.0`, `viva=1.0 (4/4)`, `quiz=1.0`, `weakness=1.0`, `pyq repeat_f1=0.5` (no transitive `(0,1)` bridge; `(1,3)` outranked `(0,3)` in lexical overlap).
  - `unseen_reliability`: `syllabus=1.0`, `pyq=1.0`, `quiz=1.0` (`comparison_mcqs=1`), `weakness=1.0`, `viva=0.5 (1/2)` (`unseen-viva-1` paraphrased `"all-or-nothing"` vs `"executes completely or has no effect"` scored `1.6` due to offline lexical limits).

## Neural Embeddings Integration (`all-MiniLM-L6-v2` ONNX CPU)

Branch: `feature/neural-embeddings` (backup: `backup-before-neural-embeddings` at `e66f9d0`).

- **Inference Runtime**: Lightweight offline ONNX Runtime CPU (`onnxruntime 1.32.0`, `tokenizers 1.0.0` `compile()` API, `huggingface_hub 2.8.0`). No PyTorch dependency and zero network calls during inference.
- **Model Storage**: Official `sentence-transformers/all-MiniLM-L6-v2` ONNX weights (`onnx/model.onnx`, `tokenizer.json`, `config.json`) stored locally under `backend/instance/models/all-MiniLM-L6-v2` (git-ignored, `*.onnx` ignored). Total disk size: **`86.66 MB`** (`86.22 MB` model file).
- **Performance (Intel i5-13420H CPU)**:
  - Cold load time: **`489.93 ms`** (`501.74 ms` first encode)
  - Warm single encode (uncached): **`5.89 ms`**
  - LRU cache hit (SHA-256 keyed, max 2048): **`0.072 ms`**
  - Batch-16 encode: **`37.12 ms`**
  - RAM delta: **`+269.53 MB`** (`30.02 MB -> 299.54 MB`)
  - Output shape: `(N, 384)` L2-normalized `float32` vectors (`DRAM` paraphrase cosine `0.6367` vs unrelated `0.0860`).
- **RAG Foundation**: Added reusable `retrieve_relevant_chunks()` helper enforcing `allowed_user_id`, `allowed_subject_ids`, and page-level metadata (no chatbot UI yet).
- **Verified Integration**: Wired into `nlp_service.compute_similarity_matrix()` (`onnx_minilm_l6_v2+keyword`) with automatic fallback to `tfidf+char_ngram+alias` when disabled or when weights are absent, and into `viva_engine.evaluate_viva_answer()` preserving contradiction, keyword-stuffing, and factual-validation guards.

### Before vs. After Highlights (TF-IDF vs. ONNX `all-MiniLM-L6-v2`)

| Case | TF-IDF | ONNX MiniLM |
| --- | ---: | ---: |
| `DBMS atomicity` paraphrase (`correct`) | `1.0/10` (`sim=0.049`) | **`6.7/10` (`sim=0.654`)** |
| `DBMS atomicity` (`incorrect`) | `1.0/10` (`sim=0.049`) | `2.2/10` (`sim=0.496`) |
| `Gray code` (`correct`) | `5.0/10` (`sim=0.137`) | **`6.5/10` (`sim=0.612`)** |
| `Gray code` (`incorrect`, contradiction) | `1.0/10` (`contra=True`) | `1.8/10` (`contra=True`) |
| `DRAM refresh` (`correct`) | `1.3/10` (`sim=0.062`) | `2.4/10` (`sim=0.389`) |
| `DRAM refresh` (`keyword stuffing`) | `3.5/10` (`stuff=True`) | `3.5/10` (`stuff=True`, `sim=0.527`) |
| `Full adder` carry (`correct`) | `1.0/10` (`sim=0.027`) | `1.3/10` (`sim=0.207`) |

- **3-Split Benchmark (`dev`, `held_out`, `unseen_reliability`)**: **`1.0` across all 5 modules with `mistakes: []`**.
- **Verified Checks (`ENABLE_LOCAL_EMBEDDINGS=true`)**:
  - Backend `pytest`: **`75 passed, 3 skipped in 23.72s`** (SQLite + 4 new neural embedding/RAG isolation/fallback tests).
  - Isolated PostgreSQL 17 integration tests: **`3 passed in 5.92s`** (78 total backend tests verified; temp cluster deleted).
  - Frontend: `npm run lint` (`0` errors/warnings), `npm run test` (`3` files, `9 passed`), `npm run build` (`✓ built in 957ms`).
  - Playwright permanent E2E (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`): **`4 passed (1.9m)`**.
- **Remaining Limitations**: Multi-sentence Viva reference excerpts dilute single-sentence paraphrases (`DRAM refresh`), English majority-condition paraphrases (`Full adder`) score low when notes contain equations, and `"never leaks"` is not yet flagged as a contradiction of `"leaks away"` without a negation-pair match. Tesseract/pytesseract OCR remains absent on this host.

## Phase 5 — Personalized AI Academic Mentor (`feature/ai-mentor`)

- **Gemini SDK Integration**: Migrated `gemini_provider.py` and `ai_service.py` to the official `google-genai` Python SDK (`3.12.0`) with configurable `GEMINI_MODEL` (default `gemini-3.5-flash-lite` after verifying `gemini-2.5-flash` returned `404` for new users). Minimal synthetic check returned `'OK.'`.
- **RAG & Personalized Context**: Added `mentor_context.py` reusing local ONNX MiniLM-L6-v2 embeddings (with TF-IDF fallback), strict `user_id`/`subject_id` isolation, page citations, syllabus/PYQ/quiz/weakness/planner/revision summaries, prompt-injection sanitization, and explicit context disclosure preview.
- **Persistent Conversation Backend**: Added `MentorConversation`, `MentorMessage`, `MentorUsage`, Alembic migration `2b8e4c7a9103` (not applied to personal `ai_study_pal_v2`), and `/api/mentor/*` SSE streaming APIs with stop, retry, rename, delete, daily per-user (`10`) and global (`200`) limits, and clearly labeled local extractive fallback.
- **AI Mentor UI**: Added lazy-loaded `MentorSection.jsx` at `/dashboard/mentor` matching glassmorphism dark/light themes, collapsible desktop history + mobile drawer, streaming responses, sanitized Markdown/GFM, code copy, KaTeX math, clickable PDF page citations, starter prompts, and English/Hindi/Hinglish preference selector.
- **Verification**: Backend pytest `84 passed, 3 skipped` (`tests/test_mentor.py`: `9 passed`); isolated PostgreSQL 17 integration `3/3 passed` (migration `2b8e4c7a9103` verified); live Gemini synthetic streaming test passed (`gemini-3.5-flash-lite`); Playwright `ai-mentor.spec.js` `4/4 passed` (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`); frontend `npm run lint` passed; Vitest `9 passed`; `npm run build` passed. Combined 5-page screenshot PDF saved outside Git to Downloads.
## Phase 5.2 — AI Mentor Streaming, Quality & Multi-Turn Reliability (`feature/ai-mentor`)

- **Streaming & Timeout Fixes (`bd89211`)**: Added configurable `GEMINI_FIRST_TOKEN_TIMEOUT_SECONDS=12` and `GEMINI_OVERALL_TIMEOUT_SECONDS=60` in `stream_text_with_timeouts()`, wrapped SSE `event_stream()` in `try/except`, added CRLF normalization + EOF tail flush + missing-`done` recovery in `frontend/src/api/mentor.js` and `MentorSection.jsx`, and skipped ONNX retrieval on lightweight greetings.
- **Quality, Continuation & Quotas (`104f389`, `82ef9df`)**: Raised `GEMINI_MAX_OUTPUT_TOKENS` default to `2400`, tracked `finish_reason` with safe non-private diagnostics, added `POST /api/mentor/conversations/<id>/messages/<msg_id>/continue` with overlap deduplication and **Continue Generating** button, tightened academic mentor prompt (worked examples, verified steps, no filler intros, subtle source labels, natural Hinglish), expanded chat viewport space, and updated free-tier quotas to `50`/user and `450`/global daily.
- **Multi-Turn Bug Fix (`39e9073`)**: Snapshotted `prior_messages` into plain dicts before `db.session.commit()` to eliminate `DetachedInstanceError` on follow-up turns; fixed provider badge so failed Gemini turns never falsely display `Local Fallback (Offline)`.
- **Verification**: Full backend pytest **`85 passed, 3 skipped`** (`tests/test_mentor.py`: `10/10`, including 6-turn follow-up test); frontend ESLint `0` errors; Vitest **`9/9`**; Vite build **`861ms`**; Playwright `e2e/ai-mentor.spec.js` **`4/4 passed`** (`desktop-dark`, `desktop-light`, `mobile-dark`, `mobile-light`).
- **Remaining Limitations**: Isolated Postgres `initdb` timed out under parallel disk I/O during this run (previously verified `3/3` on `2b8e4c7a9103`; no schema changes since). Full `academic-workflows.spec.js` re-run remains a follow-up.
