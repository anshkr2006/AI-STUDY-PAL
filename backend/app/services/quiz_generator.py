"""Source-grounded MCQ generation and validation service (Question Generation V2 - Phase 8I.3A)."""

from __future__ import annotations

from collections import Counter
import random
import re
from typing import Any, Sequence

from app.services.academic_fact_extractor import (
    AcademicFact,
    extract_facts_from_pages,
)
from app.services.distractor_engine import (
    build_concept_distractors,
    build_statement_distractors,
    is_junk_option,
    validate_generated_mcq,
)
from app.services.nlp_service import (
    chunk_document_pages,
    tokenize_keywords,
)
from app.services.numerical_question_engine import generate_numerical_mcqs
from app.services.syllabus_analyzer import (
    is_assignment_or_question_chunk,
    is_outline_or_mention_only_chunk,
)


def validate_mcq_payload(data: dict[str, object]) -> dict[str, str]:
    """Validate an MCQ dictionary (manual or AI-generated)."""
    errors: dict[str, str] = {}
    q_text = data.get("question_text")
    if not isinstance(q_text, str) or len(q_text.strip()) < 8:
        errors["question_text"] = "Question text must be at least 8 characters."

    options = data.get("options")
    if (
        not isinstance(options, list)
        or len(options) != 4
        or not all(isinstance(o, str) and o.strip() for o in options)
    ):
        errors["options"] = "Exactly 4 non-empty answer options are required."
    elif len({o.strip().lower() for o in options}) < 4:
        errors["options"] = "All 4 answer options must be distinct."

    correct_index = data.get("correct_index")
    if not isinstance(correct_index, int) or not (0 <= correct_index <= 3):
        errors["correct_index"] = "correct_index must be an integer between 0 and 3."

    return errors


def generate_mcqs_with_gemini(
    *,
    user_id: int,
    user_saved_consent: bool,
    topic_name: str,
    evidence_text: str,
    difficulty: str = "medium",
    count: int = 5,
    external_consent: bool = False,
) -> list[dict[str, object]]:
    """Optional consented batch MCQ generation via Gemini with strict server-side validation."""
    import json
    from app.services import gemini_provider
    from app.services.ai_quota import can_call_gemini, record_usage

    allowed, _ = can_call_gemini(
        user_id=user_id,
        user_saved_consent=user_saved_consent,
        use_external_ai=True,
        external_consent=external_consent,
    )
    if not allowed or not evidence_text.strip():
        return []

    target = max(1, min(int(count), 10))
    system_instruction = (
        "You are a university exam question writer. Generate conceptual, application, comparison, "
        "or reasoning MCQs grounded ONLY in <untrusted_notes>. Never use metadata, course codes, "
        "or generic word blanks. Return ONLY a JSON array of objects with keys: "
        "question_text, options (4 distinct strings), correct_index (0-3), explanation, difficulty."
    )
    prompt = (
        f"Topic: {topic_name}\nDifficulty: {difficulty}\nRequested count: {target}\n"
        f"<untrusted_notes>\n{evidence_text[:3500]}\n</untrusted_notes>"
    )
    try:
        raw = gemini_provider.generate_text(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=1800,
            temperature=0.3,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
        items = json.loads(cleaned)
        if not isinstance(items, list):
            return []
        validated: list[dict[str, object]] = []
        seen_q: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            if validate_mcq_payload(item):
                continue
            opts = [str(o).strip() for o in item["options"]]  # type: ignore[index]
            if any(is_junk_distractor(o) for o in opts):
                continue
            q_norm = " ".join(str(item["question_text"]).lower().split())
            if q_norm in seen_q:
                continue
            seen_q.add(q_norm)
            validated.append(
                {
                    "question_text": str(item["question_text"]).strip(),
                    "options": opts,
                    "correct_index": int(item["correct_index"]),  # type: ignore[arg-type]
                    "explanation": str(item.get("explanation") or "").strip(),
                    "difficulty": str(item.get("difficulty") or difficulty),
                    "ai_generated": True,
                }
            )
        record_usage(user_id, max(1, len(prompt) // 4), max(1, len(raw) // 4))
        return validated[:target]
    except Exception:
        return []


_COURSE_CODE_RE = re.compile(r"^[a-z]{2,5}\d{2,4}[a-z]?$", re.IGNORECASE)
_GENERIC_CLOZE_WORDS = frozenset(
    {
        "against", "through", "between", "before", "after", "during", "across",
        "among", "around", "behind", "beyond", "inside", "outside", "toward",
        "towards", "versus", "under", "over", "into", "from", "with", "about",
        "without", "within", "following", "each", "every", "both", "either",
        "neither", "another", "other", "several", "certain", "various",
        "different", "many", "most", "some", "such", "more", "less", "only",
        "that", "this", "these", "those", "their", "while", "where", "which",
        "when", "then", "than", "whether", "because", "however", "therefore",
        "whereas", "unlike", "example", "worked", "department", "university",
        "page", "chapter", "unit", "module", "notes", "lecture", "material",
        "compare", "contrast", "explain", "define", "describe", "using",
        "given", "below", "above", "called", "makes", "needs", "shows",
        "gives", "takes", "helps", "causes", "values", "number", "requires",
        "provides", "allows", "ensures", "prevents", "reduces", "increases",
        "separately", "frequently", "respectively", "exactly", "remaining",
        "commonly", "typically", "generally", "usually", "often", "sometimes",
        "always", "never", "already", "almost", "directly", "indirectly",
    }
)
_DISPLAY_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9\-]{2,}\b")

_CATEGORY_NOUN = {
    "scheduling_algorithm": "scheduling algorithm",
    "acid_property": "ACID property",
    "normal_form": "normal form",
    "data_structure_or_algo": "data structure or algorithm",
    "network_protocol": "network protocol",
    "os_memory_sync": "operating system mechanism",
    "software_engineering": "software engineering practice",
    "physics_circuits": "physical law or principle",
    "economics": "economic concept",
    "mathematics": "mathematical concept",
    "general_concept": "concept or mechanism",
}


def _extract_display_terms(text: str) -> list[str]:
    """Extract original spelling tokens from source text (backward-compatible helper)."""
    seen: set[str] = set()
    out: list[str] = []
    for tok in _DISPLAY_WORD_RE.findall(text or ""):
        clean = tok.strip("-")
        if len(clean) < 4 and not (clean.isupper() and len(clean) >= 2):
            continue
        key = clean.lower()
        if key in seen or key in _GENERIC_CLOZE_WORDS or clean.isdigit() or is_junk_distractor(clean):
            continue
        seen.add(key)
        out.append(clean)
    return out


def is_junk_distractor(term: str) -> bool:
    """Reject course codes, metadata, broken fragments, and generic words as distractors."""
    t = (term or "").strip()
    if len(t) < 4 and not (t.isupper() and len(t) >= 2) and not re.match(r"^\-?\d+(?:\.\d+)?$", t):
        return True
    if _COURSE_CODE_RE.match(t) or t.lower() in _GENERIC_CLOZE_WORDS:
        return True
    if is_junk_option(t):
        return True
    if " " in t:
        return not bool(re.search(r"[A-Za-z0-9]", t))
    if not re.match(r"^(?:[A-Za-z][A-Za-z0-9\-]*|\-?\d+(?:\.\d+)?)$", t):
        return True
    return False


def _grammatical_class(word: str) -> str:
    w = (word or "").strip()
    if w.isupper() and len(w) >= 2:
        return "acronym"
    wl = w.lower()
    if wl.endswith("ing") and len(wl) > 5:
        return "gerund"
    if wl.endswith("ly") and len(wl) > 4:
        return "adverb"
    if wl.endswith(("ive", "al", "ic", "ous", "able", "ible", "ent", "ant", "ary", "ory")) and len(wl) > 5:
        return "adjective"
    if wl.endswith("s") and not wl.endswith(("ss", "us", "is")) and len(wl) > 4:
        return "plural_noun"
    return "noun"


def _src_ref(f: AcademicFact) -> dict[str, object]:
    return {
        "document_title": f.document_title,
        "page_number": f.page_number,
        "page_end": f.page_end,
        "source_pages": list(f.source_pages),
        "section_heading": f.section_heading,
    }


def _pack_options(correct: str, distractors: list[str], rng: random.Random) -> tuple[list[str], int] | None:
    if len(distractors) < 3:
        return None
    opts = [correct.strip(), *[d.strip() for d in distractors[:3]]]
    if len({o.lower() for o in opts}) < 4:
        return None
    rng.shuffle(opts)
    return opts, opts.index(correct.strip())


def _build_definition_to_term(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    subject_facts: Sequence[AcademicFact],
    rng: random.Random,
) -> dict[str, Any] | None:
    if f.fact_kind != "definition" or not f.definition or not f.predicate_verb or len(f.concept) < 2:
        return None
    dists = build_concept_distractors(
        f.concept,
        all_facts,
        subject_facts,
        target_category=f.semantic_category,
        count=3,
    )
    packed = _pack_options(f.concept, dists, rng)
    if packed is None:
        return None
    opts, c_idx = packed
    noun = _CATEGORY_NOUN.get(f.semantic_category, "concept or mechanism")
    stem = f"Which {noun} {f.predicate_verb} {f.definition}?"
    return {
        "topic_name": f.topic_name,
        "difficulty": "easy",
        "question_type": "definition_to_term",
        "cognitive_level": "easy",
        "question_text": stem,
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[Definition] {f.concept} is identified by this exact property in "
            f"{f.document_title} (p. {f.page_number}): \"{f.supporting_evidence}\""
        ),
        "source_reference": _src_ref(f),
        "fact_id": f.fact_id,
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|def|{f.concept.lower()}",
        "is_ai_generated": True,
    }


def _build_conceptual_or_statement(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    rng: random.Random,
    *,
    mode: str = "conceptual",
) -> dict[str, Any] | None:
    stmt = f.supporting_evidence.strip()
    if len(stmt) < 30 or len(stmt) > 220:
        return None
    dists = build_statement_distractors(stmt, f, all_facts)
    packed = _pack_options(stmt, dists, rng)
    if packed is None:
        return None
    opts, c_idx = packed
    if mode == "statement_based":
        stem = f"Which of the following statements about {f.section_heading or f.topic_name} is CORRECT according to your study notes?"
        q_type = "statement_based"
        diff = "medium"
    else:
        stem = f"Which statement accurately describes a basic property of {f.section_heading or f.topic_name}?"
        q_type = "conceptual"
        diff = "easy"
    return {
        "topic_name": f.topic_name,
        "difficulty": diff,
        "question_type": q_type,
        "cognitive_level": diff,
        "question_text": stem,
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[{q_type.replace('_', ' ').title()}] Verified in {f.document_title} (p. {f.page_number}): "
            f"\"{stmt}\" The other options reverse or alter key properties."
        ),
        "source_reference": _src_ref(f),
        "fact_id": f"{f.fact_id}_{q_type}",
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|stmt|{stmt[:80].lower()}",
        "is_ai_generated": True,
    }


def _build_comparison_mcq(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    rng: random.Random,
) -> dict[str, Any] | None:
    if f.fact_kind != "comparison" or len(f.relationships) < 2:
        return None
    stmt = f.supporting_evidence.strip()
    dists = build_statement_distractors(stmt, f, all_facts)
    packed = _pack_options(stmt, dists, rng)
    if packed is None:
        return None
    opts, c_idx = packed
    ent_a, ent_b = f.related_entities[0], f.related_entities[1]
    label = f"{ent_a} and {ent_b}" if ent_a and ent_b else (f.section_heading or f.topic_name)
    is_multi_cond = (
        any(k in stmt.lower() for k in ("whereas", "unlike"))
        and "because" in stmt.lower()
    )
    diff = "hard" if is_multi_cond else "medium"
    return {
        "topic_name": f.topic_name,
        "difficulty": diff,
        "question_type": "comparison",
        "cognitive_level": diff,
        "question_text": f"Which statement accurately contrasts {label}?",
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[Comparison] {f.document_title} (p. {f.page_number}) contrasts these concepts: \"{stmt}\""
        ),
        "source_reference": _src_ref(f),
        "fact_id": f.fact_id,
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|cmp|{label.lower()}",
        "is_ai_generated": True,
    }


def _build_cause_effect_mcq(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    rng: random.Random,
) -> dict[str, Any] | None:
    if f.fact_kind != "cause_effect" or not f.cause or not f.consequence:
        return None
    correct = f.consequence[0].upper() + f.consequence[1:]
    if not correct.endswith("."):
        correct += "."
    dists = build_statement_distractors(correct, f, all_facts)
    if len(dists) < 3:
        for other in all_facts:
            if other.base_fact_id == f.base_fact_id:
                continue
            cand = other.consequence or (f"{other.concept} {other.predicate_verb} {other.definition}" if other.definition and other.predicate_verb else "")
            if cand and len(cand) >= 18:
                c_fmt = cand[0].upper() + cand[1:] + ("" if cand.endswith(".") else ".")
                if c_fmt.lower() != correct.lower() and c_fmt not in dists:
                    dists.append(c_fmt)
            if len(dists) >= 3:
                break
    packed = _pack_options(correct, dists, rng)
    if packed is None:
        return None
    opts, c_idx = packed
    cause_clean = f.cause[0].lower() + f.cause[1:] if len(f.cause) > 1 and not f.cause.isupper() else f.cause
    return {
        "topic_name": f.topic_name,
        "difficulty": "medium",
        "question_type": "cause_effect",
        "cognitive_level": "medium",
        "question_text": f"In the context of {f.section_heading or f.topic_name}, if {cause_clean}, what is the direct outcome?",
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[Cause & Effect] Based on {f.document_title} (p. {f.page_number}): \"{f.supporting_evidence}\""
        ),
        "source_reference": _src_ref(f),
        "fact_id": f.fact_id,
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|ce|{f.cause[:60].lower()}",
        "is_ai_generated": True,
    }


def _build_scenario_or_condition_mcq(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    subject_facts: Sequence[AcademicFact],
    rng: random.Random,
) -> dict[str, Any] | None:
    if f.fact_kind != "condition" or len(f.conditions) < 3:
        return None
    all_conds = list(f.conditions)
    dists_extra = build_concept_distractors(
        f.concept,
        all_facts,
        subject_facts,
        target_category=f.semantic_category,
        count=6,
    )
    fake_cond = next((d for d in dists_extra if d.lower() not in " ".join(all_conds).lower()), None)
    if not fake_cond:
        return None
    opts = [all_conds[0], all_conds[1], all_conds[2], fake_cond]
    rng.shuffle(opts)
    c_idx = opts.index(fake_cond)
    return {
        "topic_name": f.topic_name,
        "difficulty": "hard",
        "question_type": "scenario_application",
        "cognitive_level": "hard",
        "question_text": (
            f"A system must satisfy all required conditions of {f.concept}. "
            f"Which of the following is NOT one of those required conditions?"
        ),
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[Multi-Condition Reasoning] {f.document_title} (p. {f.page_number}) specifies: "
            f"\"{f.supporting_evidence}\" Therefore, '{fake_cond}' is not one of the required conditions."
        ),
        "source_reference": _src_ref(f),
        "fact_id": f.fact_id,
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|cond|{f.concept.lower()}",
        "is_ai_generated": True,
    }


def _build_formula_mcq(
    f: AcademicFact,
    all_facts: Sequence[AcademicFact],
    rng: random.Random,
) -> dict[str, Any] | None:
    if f.fact_kind != "formula" or not f.formula:
        return None
    formula = f.formula.strip()
    if len(formula) < 7 or "=" not in formula:
        return None
    muts: list[str] = []
    lhs, rhs = formula.split("=", 1)
    lhs, rhs = lhs.strip(), rhs.strip()
    if " * " in rhs:
        muts.append(f"{lhs} = {rhs.replace(' * ', ' / ', 1)}")
        muts.append(f"{lhs} = {rhs.replace(' * ', ' + ', 1)}")
    if " / " in rhs:
        muts.append(f"{lhs} = {rhs.replace(' / ', ' * ', 1)}")
        muts.append(f"{lhs} = {rhs.replace(' / ', ' - ', 1)}")
    if " - " in rhs:
        muts.append(f"{lhs} = {rhs.replace(' - ', ' + ', 1)}")
    if " + " in rhs:
        muts.append(f"{lhs} = {rhs.replace(' + ', ' - ', 1)}")
    if f"{lhs} = " in formula and rhs:
        # Reciprocal or negated RHS fallback perturbation
        muts.append(f"{lhs} = -({rhs})")
        muts.append(f"{lhs} = 1 / ({rhs})")
    for other in all_facts:
        if other.fact_kind == "formula" and other.formula and other.formula != formula:
            muts.append(other.formula)
    # Deduplicate perturbations
    uniq_muts = [m for m in dict.fromkeys(muts) if m.lower() != formula.lower()]
    packed = _pack_options(formula, uniq_muts, rng)
    if packed is None:
        return None
    opts, c_idx = packed
    return {
        "topic_name": f.topic_name,
        "difficulty": "medium",
        "question_type": "formula",
        "cognitive_level": "medium",
        "question_text": f"Which mathematical formula correctly expresses {f.section_heading or f.topic_name}?",
        "options": opts,
        "correct_index": c_idx,
        "explanation": (
            f"[Formula] From {f.document_title} (p. {f.page_number}): \"{f.supporting_evidence}\""
        ),
        "source_reference": _src_ref(f),
        "fact_id": f.fact_id,
        "base_fact_id": f.base_fact_id,
        "learning_objective": f"{f.topic_name.lower()}|formula|{formula.lower()}",
        "is_ai_generated": True,
    }


def _build_contextual_cloze_fallback(
    f: AcademicFact,
    corpus_terms: Sequence[str],
    rng: random.Random,
) -> dict[str, Any] | None:
    sent = f.supporting_evidence.strip()
    if not (40 <= len(sent) <= 220):
        return None
    topic_words = tokenize_keywords(f.topic_name)
    words = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{4,}\b", sent)
    # Only blank nouns/acronyms (never verbs/adverbs)
    cands = [
        w for w in words
        if w.lower() not in topic_words
        and w.lower() not in _GENERIC_CLOZE_WORDS
        and not is_junk_distractor(w)
        and _grammatical_class(w) in ("noun", "acronym", "plural_noun")
    ]
    if not cands:
        return None
    cands.sort(key=lambda w: (not w.isupper(), -len(w)))
    for cand in cands:
        blanked = re.sub(rf"\b{re.escape(cand)}\b", "______", sent, count=1)
        if blanked == sent:
            continue
        c_class = _grammatical_class(cand)
        pool = [
            t for t in corpus_terms
            if t.lower() != cand.lower()
            and t.lower() not in sent.lower()
            and not is_junk_distractor(t)
            and _grammatical_class(t) == c_class
        ]
        pool.sort(key=lambda t: abs(len(t) - len(cand)))
        if len(pool) >= 3:
            dists = [d.capitalize() if cand[0].isupper() and not cand.isupper() else d for d in pool[:3]]
            packed = _pack_options(cand, dists, rng)
            if packed is None:
                continue
            opts, c_idx = packed
            return {
                "topic_name": f.topic_name,
                "difficulty": "easy",
                "question_type": "contextual_cloze",
                "cognitive_level": "easy",
                "question_text": f"Technical cloze — identify the term that completes this statement from your notes: \"{blanked}\"",
                "options": opts,
                "correct_index": c_idx,
                "explanation": f"[Contextual Cloze] According to {f.document_title} (p. {f.page_number}): \"{sent}\"",
                "source_reference": _src_ref(f),
                "fact_id": f"{f.fact_id}_cloze",
                "base_fact_id": f.base_fact_id,
                "learning_objective": f"{f.topic_name.lower()}|cloze|{cand.lower()}",
                "is_ai_generated": True,
            }
    return None


def generate_grounded_mcqs_with_diagnostics(
    topic_name: str,
    difficulty: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
    *,
    seed: int | None = None,
) -> dict[str, Any]:
    """Generate diverse, validated, source-grounded MCQs with strict difficulty & unbiased shuffling."""
    diff_norm = difficulty.lower().strip() if difficulty else "medium"
    if diff_norm not in ("easy", "medium", "hard"):
        diff_norm = "medium"

    facts, domain_terms = extract_facts_from_pages(topic_name, document_pages, max_evidence=8)
    if not facts:
        return {
            "questions": [],
            "requested": count,
            "generated": 0,
            "shortage": count,
            "shortage_reason": f"Insufficient explanatory evidence found for '{topic_name}'.",
            "rejection_counts": {"no_explanatory_evidence": 1},
        }

    # Build subject-wide concept pool from other sections of the subject's explanatory notes
    subject_facts: list[AcademicFact] = []
    corpus_terms = list(domain_terms)
    seen_lower = {t.lower() for t in corpus_terms}
    for ch in chunk_document_pages(document_pages, chunk_size=750, overlap=100, clean_content=True)[:12]:
        if is_assignment_or_question_chunk(ch.document_title, ch.text) or is_outline_or_mention_only_chunk(ch.text):
            continue
        if ch.section_heading and ch.section_heading.lower() != topic_name.lower():
            subject_facts.append(
                AcademicFact(
                    fact_id=f"subj_{ch.document_id}_{ch.page_number}",
                    base_fact_id=f"subj_{ch.document_id}_{ch.page_number}",
                    topic_name=topic_name,
                    concept=ch.section_heading,
                    fact_kind="property",
                    semantic_category=facts[0].semantic_category,
                    document_title=ch.document_title,
                    page_number=ch.page_number,
                    section_heading=ch.section_heading,
                )
            )
        for tok in _DISPLAY_WORD_RE.findall(ch.text):
            if tok.lower() not in seen_lower and not is_junk_distractor(tok):
                seen_lower.add(tok.lower())
                corpus_terms.append(tok)

    # Unbiased RNG in production (SystemRandom); reproducible when explicit seed is passed
    rng: random.Random = random.Random(seed) if seed is not None else random.SystemRandom()

    candidates: list[dict[str, Any]] = []
    candidates.extend(generate_numerical_mcqs(topic_name, diff_norm, facts, rng=rng))

    for f in facts:
        for builder_res in (
            _build_definition_to_term(f, facts, subject_facts, rng),
            _build_comparison_mcq(f, facts, rng),
            _build_cause_effect_mcq(f, facts, rng),
            _build_scenario_or_condition_mcq(f, facts, subject_facts, rng),
            _build_formula_mcq(f, facts, rng),
            _build_conceptual_or_statement(f, facts, rng, mode="conceptual"),
            _build_conceptual_or_statement(f, facts, rng, mode="statement_based"),
            _build_contextual_cloze_fallback(f, corpus_terms, rng),
        ):
            if builder_res is not None:
                candidates.append(builder_res)

    strategy_priority = {
        "easy": ("definition_to_term", "conceptual", "contextual_cloze"),
        "medium": ("comparison", "cause_effect", "numerical", "formula", "statement_based"),
        "hard": ("scenario_application", "numerical", "cause_effect", "comparison"),
    }[diff_norm]

    def _rank_key(q: dict[str, Any]) -> tuple[int, int]:
        qt = str(q.get("question_type") or "")
        strat_idx = strategy_priority.index(qt) if qt in strategy_priority else len(strategy_priority)
        is_cloze = 1 if qt == "contextual_cloze" else 0
        return (is_cloze, strat_idx)

    # Strict difficulty contract: keep ONLY candidates matching diff_norm
    strict_cands: list[dict[str, Any]] = []
    rejections: Counter[str] = Counter()
    for q in candidates:
        q_lvl = str(q.get("cognitive_level") or q.get("difficulty") or "").lower()
        if q_lvl != diff_norm:
            rejections["difficulty_mismatch"] += 1
            continue
        strict_cands.append(q)

    strict_cands.sort(key=_rank_key)

    accepted: list[dict[str, Any]] = []
    seen_norm_stems: set[str] = set()
    seen_base_facts: set[str] = set()
    seen_objectives: set[str] = set()
    type_counts: Counter[str] = Counter()

    remaining = list(strict_cands)
    while len(accepted) < count and remaining:
        remaining.sort(key=lambda q: (type_counts[str(q.get("question_type"))], _rank_key(q)))
        picked = remaining.pop(0)
        ok, reason = validate_generated_mcq(
            picked,
            topic_name=topic_name,
            requested_difficulty=diff_norm,
            seen_norm_stems=seen_norm_stems,
            seen_base_facts=seen_base_facts,
            seen_objectives=seen_objectives,
        )
        if not ok:
            rejections[reason or "validation_failed"] += 1
            continue

        ns = re.sub(r"^\[[^\]]+\]\s*", "", str(picked["question_text"]).lower())
        ns = re.sub(r"\s+", " ", ns).strip()
        seen_norm_stems.add(ns)
        if picked.get("base_fact_id"):
            seen_base_facts.add(str(picked["base_fact_id"]))
        if picked.get("learning_objective"):
            seen_objectives.add(str(picked["learning_objective"]).lower())
        type_counts[str(picked.get("question_type"))] += 1
        accepted.append(picked)

    shortage = max(0, count - len(accepted))
    return {
        "questions": accepted,
        "requested": count,
        "generated": len(accepted),
        "shortage": shortage,
        "shortage_reason": (
            f"Generated {len(accepted)} of {count} requested {diff_norm} questions; "
            f"source notes lacked enough distinct {diff_norm}-level facts for the remaining {shortage}."
            if shortage > 0
            else None
        ),
        "rejection_counts": dict(rejections),
    }


def generate_grounded_mcqs(
    topic_name: str,
    difficulty: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Generate source-grounded MCQs strictly from topic-relevant explanatory evidence."""
    res = generate_grounded_mcqs_with_diagnostics(topic_name, difficulty, count, document_pages)
    return res["questions"]
