# PHASE 8A PROGRESS — Academic Intelligence & Accuracy Engine

- **Base branch:** `feature/blueprint-polish` (`fb7f8a3`)
- **Active branch:** `feature/phase8a-academic-engine`

## Completed Stages

- [x] **Step 0 — Branch & Safety:** Created `feature/phase8a-academic-engine` from `fb7f8a3` (old Phase 3 `feature/academic-intelligence` branch preserved intact). Zero DB/auth/UI/push changes.
- [x] **Step 1 — Audit:** Identified root causes across `evidence_selector.py`, `quiz_generator.py`, `viva_engine.py`, `sm2.py`, `mentor_context.py`, and `syllabus_analyzer.py`.
- [x] **Step 3 & 4 — Topic-Sensitive Mixed-Page Retrieval (`evidence_selector.py`):** Added `filter_topic_sentences()` with per-sentence relevance thresholds + immediate anaphoric follow-up preservation; set `clean_text = excerpt` so callers never bypass filtering; supported both `category` and `document_category`.
- [x] **Step 5 — Offline Quiz Quality (`quiz_generator.py`):** Routed `generate_grounded_mcqs()` through `select_explanatory_evidence()` + `filter_topic_sentences()`, rejecting syllabus metadata, PYQ prompts, junk distractors, and off-topic sentences.
- [x] **Step 6 — Viva Missing-Concept Cleanup (`viva_engine.py`):** Filtered `missing_concepts` to meaningful readable terms (no raw short math noise like `ab`, `4-variable`).
- [x] **Step 7 — Comparative Flashcards (`sm2.py`):** Used strictly topic-filtered `excerpt`, paired complementary comparative sentences (SRAM/DRAM, Moore/Mealy, TCP/UDP, Stack/Queue), removed generic pronoun-heavy templates.
- [x] **Step 8 — AI Mentor Offline Ranking (`mentor_context.py`):** Purpose-aware category ranking (strongly favors `notes` for conceptual questions; boosts `pyq` only for explicit past-paper queries; excludes unrelated PYQs when notes already retrieved).
- [x] **Step 9 — Weighted Coverage Audit (`syllabus_analyzer.py`):** Confirmed `40.7%` is mathematically consistent with continuous mean `round(mean(coverage_score) * 100, 1)`; aligned drifted docstring & `SCORING_FORMULA_DOC` to actual implemented constants (`0.50/0.50`, `covered >= 0.42`).
- [x] **Step 11 & 12 — Automated Tests:**
  - `tests/test_phase8a_academic_accuracy.py`: **`6 passed in 4.77s`** (DECA, DBMS, OS, CN, DSA, held-out Thermodynamics).
  - Full backend pytest suite: **`119 passed, 3 skipped in 30.03s`**.
- [x] **Step 13 — Evidence PDF (outside Git):** `C:\Users\Ansh Kumar\Downloads\AI_Study_Pal_Phase8A_Academic_Quality.pdf` (`3` pages, `24.5 KB`, visually inspected).

## Remaining Known Limitations (Honest)
1. Partial Viva answer `"SRAM is faster than DRAM and does not need refresh."` scored `3.0/10` because `"does not"` triggered the sentence-level negation detector against the affirmative `"retains"` sentence (candidate for Phase 8B polarity-pair check).
2. Distractor fallback on single-sentence quizzes (e.g., Gray Code) still draws generic CS terms (`Concurrency`, `Normalization`, `Indexing`) when fewer than 3 same-topic distractors exist.
3. Optional Gemini-powered generation remains strictly opt-in behind user consent and `50`/`450` daily quota.
