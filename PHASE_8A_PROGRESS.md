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

## Phase 8A.1 — Final Academic Quality Corrections

- [x] **Binary Search empty retrieval fixed (`evidence_selector.py`):** Expanded `_PROSE_CUE_RE` with standard declarative academic verbs (`locates`, `divides`, `searches`, `halves`, `coordinates`, `repeats`, etc.). Verified non-empty isolated retrieval of Binary Search from mixed-topic DSA page.
- [x] **MCQ distractor quality (`quiz_generator.py`):** Added morphological grammatical-role matching (`_grammatical_class`), expanded `_GENERIC_CLOZE_WORDS`, and **removed** the hardcoded unrelated CS fallback pool (`Concurrency`/`Normalization`/`Indexing`). Generator now cleanly abstains on single-sentence inputs lacking 3 compatible distractors.
- [x] **Viva false contradictions fixed (`viva_engine.py`):** Added `_clauses_with_inherited_entities()` + `_negated_scope_terms()` so negation mismatch only triggers when both clauses share the same subject entity AND the negated predicate term itself appears in the opposing clause. Verified: Correct `8.5/10` (`contradiction=False`) > Partial `7.2/10` (`contradiction=False`) > Wrong `3.0/10` (`contradiction=True`).
- [x] **Human-readable Viva missing concepts (`viva_engine.py`):** Added `_build_display_term_map()` mapping internal stems back to readable words (`cycl` → `cycles`).
- [x] **Evidence PDF:** `C:\Users\Ansh Kumar\Downloads\AI_Study_Pal_Phase8A_1_Final.pdf` (`3` pages, `17.7 KB`, visually inspected all 3 pages).
- [x] **Next Planned Phase:** **Phase 8B — Intelligent Mistake Notebook** (deferred; not implemented in this session).
