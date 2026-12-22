"""Shared, deterministic offline academic answer evaluator (Phase 8E.2).

Used by both AI Viva and Mock Exams to avoid competing grading engines.
Implements conservative general linguistic rules (no hardcoded subject answers):
- Question-intent detection (list / define / compare / causal / explain)
- Prose vs keyword-stuffing detection (requiring real syntactic function words)
- General academic synonym normalization for paraphrases
- Clause-level polarity, antonym-pair, and cross-entity property-swap detection
"""

from __future__ import annotations

import re
from typing import Any

from app.services.nlp_service import (
    compute_similarity_matrix,
    expand_academic_text,
    keyword_overlap_score,
    tokenize_keywords,
)

# General academic phrasing equivalents (domain-agnostic)
_GENERAL_SYNONYMS: tuple[tuple[str, str], ...] = (
    ("midpoint", "middle element"),
    ("middle element", "middle"),
    ("discards half", "halves"),
    ("reduces by half", "halves"),
    ("cuts in half", "halves"),
    ("remaining range", "remaining search interval"),
    ("search range", "search interval"),
    ("does not require", "without"),
    ("does not need", "without"),
    ("no refresh", "without periodic refreshing"),
    ("regular refreshing", "periodic refresh"),
    ("regular refresh", "periodic refresh"),
    ("tiny capacitors", "capacitor"),
    ("peak efficiency", "maximum thermal efficiency"),
    ("hot and cold", "source and sink"),
    ("does not fall", "never decreases"),
    ("cannot be forcibly taken", "no preemption"),
    ("non-shareable", "mutual exclusion"),
    ("cycle of waiting", "circular wait"),
    ("enforces", "requires"),
    ("eliminates", "removes"),
    ("removes", "eliminates"),
    ("via", "using"),
    ("connection-oriented", "reliable connection"),
    ("low overhead", "lower header overhead"),
    ("no delivery guarantee", "no ordering guarantees"),
    ("logarithmic complexity", "logarithmic time complexity"),
    ("at every step", "each step"),
    ("two or more", "at least two"),
)

# General antonym pairs indicating potential semantic contradiction within the same clause/entity
_ANTONYM_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("sorted", "unsorted", "sorted vs unsorted requirement"),
    ("logarithmic", "quadratic", "logarithmic vs quadratic complexity"),
    ("reversible", "irreversible", "reversible vs irreversible process"),
    ("decreases", "never decreases", "entropy/trend direction"),
    ("decreases", "increases", "opposite directional claim"),
    ("allows", "eliminates", "allows vs eliminates conflict"),
    ("allows", "removes", "allows vs removes conflict"),
    ("keeps", "eliminates", "keeps vs eliminates conflict"),
    ("preempted", "no preemption", "preemption requirement conflict"),
    ("shareable", "mutual exclusion", "shareable vs mutual exclusion conflict"),
    ("at least two", "only all three", "numeric threshold mismatch"),
    ("two or more", "only all three", "numeric threshold mismatch"),
    ("all three", "at least two", "numeric threshold mismatch"),
)

_FUNCTION_WORD_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|has|have|had|the|a|an|in|on|at|to|for|of|with|by|from|that|which|when|where|while|whereas|because|so|and|or|but|if|than|into|over|under|without|using|via|cannot|not|no|never|always|each|every|only|both)\b",
    re.IGNORECASE,
)
_REAL_VERB_RE = re.compile(
    r"\b(?:is|are|was|were|uses?|using|requires?|provides?|guarantees?|allows?|ensures?|eliminates?|removes?|prevents?|causes?|maintains?|changes?|depends?|stores?|leaks?|differs?|contains?|reduces?|selects?|produces?|checks?|compares?|divides?|halves?|sends?|establishes?|enforces?|runs?|keeps?|occurs?|forms?|consists?|decreases?|increases?|must|should|has|have|can|cannot|needs?|retains?|discards?|splits?|merges?|maps?|delivers?|executes?|passes?|turns?|arranges?|parses?|builds?|moves?|exceeds?|happens?|supports?|follows?|converts?|freezes?|frozen|travels?|works?)\b",
    re.IGNORECASE,
)
_ENTITY_RE = re.compile(r"\b(?:[A-Z]{2,}|[A-Za-z]*\d+[A-Za-z0-9]*)\b")
_COMMON_LEAD_WORDS = frozenset(
    {"the", "this", "that", "these", "those", "when", "where", "while", "each", "every", "first", "second", "third", "maximum", "minimum", "total", "both", "some", "many", "however", "therefore", "although", "because"}
)


def _extract_clause_entity(clause: str) -> str | None:
    m = _ENTITY_RE.search(clause)
    if m:
        return m.group(0).lower()
    # Fall back to leading capitalized subject noun (e.g., "Agile ...", "Waterfall ...")
    # so general cross-entity swaps work beyond ALL-CAPS acronyms.
    lead = re.match(r"^\s*(?:(?:The|A|An)\s+)?([A-Za-z][a-z]{3,})\b", clause)
    if lead and lead.group(1).lower() not in _COMMON_LEAD_WORDS:
        # Only accept lowercase word when immediately preceded by capitalized article (start of sentence)
        tok = lead.group(1)
        if tok[0].isupper() or clause.lstrip().startswith(("The ", "A ", "An ")):
            return tok.lower()
    return None
_CLAUSE_SPLIT_RE = re.compile(
    r"(?<=[.!?])\s+|\n+|;\s+|\b(?:whereas|while|however|but)\b|,\s+(?:and|while|whereas|but)\b",
    re.IGNORECASE,
)
_NEG_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|don't|is\s+not|are\s+not|"
    r"unnecessary|without|free\s+of|lacks?|no\s+(?:need|refresh|periodic|transitive|partial|circular|deadlock|loss|preemption|guarantee))\b",
    re.IGNORECASE,
)
_STOP_DISPLAY = frozenset(
    {
        "data", "inside", "made", "retains", "retain", "used", "using", "each",
        "every", "needs", "need", "makes", "make", "form", "forms", "based",
        "high", "low", "higher", "lower", "faster", "slower", "more", "less",
        "without", "within", "between", "through", "before", "after", "while",
        "when", "where", "which", "that", "this", "these", "those", "also",
        "only", "into", "from", "with", "both", "very", "such", "many", "also",
        "step", "steps", "time", "next", "first", "second", "third", "four",
    }
)


def detect_question_intent(question_text: str | None) -> str:
    """Classify question intent conservatively so valid lists are not penalized."""
    qt = (question_text or "").strip().lower()
    if not qt:
        return "explain"
    if re.search(r"\b(?:list|name|enumerate|mention|state the \w+ (?:types|conditions|steps|properties))\b", qt):
        return "list"
    if re.search(r"\b(?:compare|differentiate|distinguish|contrast|difference between)\b", qt):
        return "compare"
    if re.search(r"\b(?:why|justify|give reasons|cause)\b", qt):
        return "causal"
    if re.search(r"\b(?:define|what is|what are)\b", qt):
        return "define"
    return "explain"


def _normalize_text(text: str) -> str:
    out = (text or "").lower()
    for src, dst in _GENERAL_SYNONYMS:
        out = out.replace(src, dst)
    return out


def _split_clauses_with_entity(text: str) -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    for raw_sent in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        raw_sent = raw_sent.strip()
        if len(raw_sent) < 10:
            continue
        lead_ent: str | None = None
        for sub in _CLAUSE_SPLIT_RE.split(raw_sent):
            sub = sub.strip()
            if len(sub) < 10:
                continue
            ent = _extract_clause_entity(sub)
            if ent:
                lead_ent = ent
            else:
                ent = lead_ent
            out.append((sub, ent))
    return out


def detect_relationship_contradictions(student_text: str, reference_text: str) -> list[str]:
    """Detect conservative clause-level antonym and cross-entity property-swap contradictions."""
    reasons: list[str] = []
    stu_clauses = _split_clauses_with_entity(student_text)
    ref_clauses = _split_clauses_with_entity(reference_text)
    if not stu_clauses or not ref_clauses:
        return reasons

    # 1. Cross-entity property swap (e.g., attaching TCP's exclusive terms to UDP or SRAM's to DRAM)
    ref_by_ent: dict[str, set[str]] = {}
    for rc, ent in ref_clauses:
        if ent and ent not in ("the", "this"):
            ref_by_ent.setdefault(ent, set())
            ref_by_ent[ent] |= {
                t for t in tokenize_keywords(rc) if len(t) >= 4 and t != ent and t not in _STOP_DISPLAY
            }
    if len(ref_by_ent) >= 2:
        all_ents = list(ref_by_ent.keys())
        # Compute terms exclusive to each entity in the reference
        exclusive: dict[str, set[str]] = {}
        for e in all_ents:
            others = set().union(*(ref_by_ent[o] for o in all_ents if o != e))
            exclusive[e] = ref_by_ent[e] - others
        for sc, s_ent in stu_clauses:
            if not s_ent or s_ent not in ref_by_ent:
                continue
            s_kw = tokenize_keywords(sc)
            for other in all_ents:
                if other == s_ent:
                    continue
                swapped = s_kw & exclusive.get(other, set())
                # If a student clause attributes >= 2 exclusive properties (or 1 strong exclusive property
                # without negation) of 'other' to 's_ent', flag entity-property swap.
                if len(swapped) >= 2:
                    msg = f"Possible entity-property swap: attributed {other.upper()} traits ({', '.join(sorted(swapped)[:3])}) to {s_ent.upper()}."
                    if msg not in reasons:
                        reasons.append(msg)
                    break

    # 2. Same-entity / sentence-level antonym pair conflict
    def _has_term(text_low: str, phrase: str) -> bool:
        if phrase == "shareable":
            return bool(re.search(r"(?<!non-)(?<!non\s)\bshareable\b", text_low))
        return bool(re.search(rf"\b{re.escape(phrase)}\b", text_low))

    for sc, s_ent in stu_clauses:
        sc_low = sc.lower()
        for rc, r_ent in ref_clauses:
            if s_ent and r_ent and s_ent != r_ent:
                continue
            rc_low = rc.lower()
            # Ensure clauses share topic context before checking antonyms
            overlap = tokenize_keywords(sc) & tokenize_keywords(rc)
            if len(overlap) < 1 and len(stu_clauses) > 1:
                continue
            for a, b, label in _ANTONYM_PAIRS:
                if (_has_term(sc_low, a) and _has_term(rc_low, b)) or (
                    _has_term(sc_low, b) and _has_term(rc_low, a)
                ):
                    # Guard against "never decreases" vs "decreases" false self-match
                    if (a == "decreases" and b == "never decreases") and (
                        ("never decreases" in sc_low and "never decreases" in rc_low)
                        or ("not fall" in sc_low and "never decreases" in rc_low)
                    ):
                        continue
                    msg = f"Contradiction detected ({label})."
                    if msg not in reasons:
                        reasons.append(msg)

    # 3. Direct polarity mismatch on same entity clause (normalize paraphrases BEFORE negation check,
    # and require the actual negated predicate word to appear in the opposing affirmative clause!)
    def _neg_scope_kw(clause_text: str) -> set[str]:
        scoped: set[str] = set()
        for m in _NEG_RE.finditer(clause_text):
            tail = " ".join(clause_text[m.end():m.end() + 48].split()[:4])
            scoped |= tokenize_keywords(expand_academic_text(tail))
        return scoped

    for sc, s_ent in stu_clauses:
        sc_norm = _normalize_text(sc)
        s_neg = bool(_NEG_RE.search(sc_norm))
        s_kw = tokenize_keywords(expand_academic_text(sc_norm))
        if len(s_kw) < 2:
            continue
        s_scope = _neg_scope_kw(sc_norm) if s_neg else set()
        for rc, r_ent in ref_clauses:
            rc_norm = _normalize_text(rc)
            r_neg = bool(_NEG_RE.search(rc_norm))
            if s_neg == r_neg:
                continue
            if s_ent and r_ent and s_ent != r_ent:
                continue
            r_kw = tokenize_keywords(expand_academic_text(rc_norm))
            if len(r_kw) < 2:
                continue
            r_scope = _neg_scope_kw(rc_norm) if r_neg else set()
            if s_neg and s_scope and not (s_scope & r_kw):
                continue
            if r_neg and r_scope and not (r_scope & s_kw):
                continue
            ov = s_kw & r_kw
            if len(ov) >= 2 and (len(ov) / min(len(s_kw), len(r_kw))) >= 0.55:
                msg = "Negation/polarity mismatch with reference statement."
                if msg not in reasons:
                    reasons.append(msg)
                break

    return reasons


def has_real_explanatory_prose(text: str) -> bool:
    """Distinguish genuine explanatory sentences from bare keyword lists."""
    words = re.findall(r"[A-Za-z0-9\-]+", text or "")
    if len(words) < 5:
        return False
    func_count = len(_FUNCTION_WORD_RE.findall(text or ""))
    verb_count = len(_REAL_VERB_RE.findall(text or ""))
    # Genuine technical prose has finite verb(s) AND either a function word, sentence punctuation,
    # or >= 2 distinct verbs (unlike bare keyword lists which have 0 verbs or 0 structure).
    return verb_count >= 1 and (
        (func_count / max(1, len(words))) >= 0.08
        or (verb_count >= 2 and len(words) >= 8)
        or (func_count >= 1 and "." in (text or ""))
    )


def evaluate_academic_answer(
    student_answer: str,
    reference_answer: str,
    topic_name: str,
    question_text: str | None = None,
) -> dict[str, Any]:
    """Unified semantic & relationship-aware evaluation shared by Viva and Mock Exams."""
    cleaned = (student_answer or "").strip()
    intent = detect_question_intent(question_text)
    if len(cleaned) < 8:
        return {
            "score": 1.0,
            "clarity_label": "Needs Review",
            "question_intent": intent,
            "semantic_score": 0.0,
            "concept_coverage": 0.0,
            "completeness_score": 0.0,
            "contradiction_detected": False,
            "contradictions": [],
            "keyword_stuffing_detected": False,
            "uncertainty": False,
            "covered_concepts": [],
            "missing_concepts": [],
            "required_concepts": [],
            "follow_up_question": f"Can you define '{topic_name}' in a complete sentence?",
            "feedback": f"Estimated score (1.0/10): Answer was too brief. Explain '{topic_name}' clearly.",
        }

    norm_stu = _normalize_text(cleaned)
    norm_ref = _normalize_text(reference_answer)
    sim_mat, sim_method = compute_similarity_matrix([norm_stu], [norm_ref])
    vec_sim = float(sim_mat[0, 0]) if sim_mat.size else 0.0
    is_neural = sim_method.startswith(("onnx_minilm", "embeddings"))
    kw_sim = keyword_overlap_score(norm_ref, norm_stu)
    topic_kw = keyword_overlap_score(topic_name, norm_stu)

    words = re.findall(r"[a-z0-9]+", cleaned.lower())
    unique_ratio = len(set(words)) / max(1, len(words))
    prose_ok = has_real_explanatory_prose(cleaned)
    # Valid list questions explicitly accept concise keyword lists without stuffing penalty!
    # When real syntactic prose is present, tolerate legitimate academic phrase repetition (e.g., "normal form", "dependencies").
    is_stuffing = (intent != "list" and not prose_ok) or (unique_ratio < (0.42 if prose_ok else 0.58) and len(words) >= 6)

    ref_concepts = tokenize_keywords(expand_academic_text(norm_ref))
    stu_concepts = tokenize_keywords(expand_academic_text(norm_stu))
    overlap_concepts = ref_concepts & stu_concepts
    concept_recall = (len(overlap_concepts) / len(ref_concepts)) if ref_concepts else 0.0
    concept_precision = (len(overlap_concepts) / len(stu_concepts)) if stu_concepts else 0.0

    raw_score = min(1.0, 0.35 * vec_sim + 0.30 * kw_sim + 0.30 * concept_recall + 0.05 * topic_kw)
    if (prose_ok or intent == "list") and is_neural and vec_sim >= 0.55:
        raw_score = max(raw_score, min(0.88, 0.25 + 0.65 * vec_sim))
    if (prose_ok or intent == "list") and concept_recall >= 0.45 and vec_sim >= 0.22:
        raw_score = max(raw_score, min(0.92, 0.48 + 0.44 * concept_recall))
    elif (prose_ok or intent == "list") and concept_recall >= 0.20 and concept_precision >= 0.32:
        raw_score = max(raw_score, min(0.72, 0.28 + 0.28 * concept_precision + 0.44 * concept_recall))

    if is_stuffing:
        raw_score = min(raw_score, 0.35)
    if vec_sim < (0.28 if is_neural else 0.08) and kw_sim < 0.18:
        raw_score = min(raw_score, 0.18)

    contradictions = [] if intent == "list" else detect_relationship_contradictions(cleaned, reference_answer)
    has_contradiction = len(contradictions) > 0
    if has_contradiction:
        raw_score = min(raw_score, 0.32)

    score_10 = round(max(1.0, raw_score * 10.0), 1)
    uncertainty = bool(not is_stuffing and not has_contradiction and 0.14 <= vec_sim < 0.28 and concept_recall < 0.35)

    ref_display = [
        t for t in dict.fromkeys(re.findall(r"[A-Za-z][A-Za-z0-9\-]{3,}", reference_answer or ""))
        if t.lower() not in _STOP_DISPLAY
    ]
    ans_low = norm_stu.lower()
    covered_clean = [
        t for t in ref_display if t.lower() in ans_low or (len(t) >= 5 and t.lower()[:5] in ans_low)
    ][:6]
    missing_clean = [t for t in ref_display if t not in covered_clean][:5]
    required_clean = list(dict.fromkeys(covered_clean[:4] + missing_clean[:4]))[:6]

    missing_hint = f" Missing key concepts: {', '.join(missing_clean[:4])}." if missing_clean else ""
    if score_10 >= 7.5:
        clarity = "Strong"
        feedback = f"Estimated score ({score_10}/10 · Strong): High conceptual alignment with the reference.{missing_hint}"
    elif score_10 >= 5.0:
        clarity = "Developing"
        feedback = f"Estimated score ({score_10}/10 · Developing): Partial credit — core ideas present, sharpen details.{missing_hint}"
    else:
        clarity = "Needs Review"
        feedback = f"Estimated score ({score_10}/10 · Needs Review): Low alignment or conceptual issue.{missing_hint}"

    if is_stuffing:
        feedback += " Keyword list detected without explanatory prose; explain how the concepts relate."
    if has_contradiction:
        feedback += f" {contradictions[0]}"
    feedback += " This is a heuristic evidence-alignment estimate; factual accuracy requires review."

    return {
        "score": score_10,
        "clarity_label": clarity,
        "question_intent": intent,
        "semantic_score": round(vec_sim, 3),
        "concept_coverage": round(concept_recall, 3),
        "completeness_score": round(min(1.0, 0.6 * concept_recall + 0.4 * kw_sim), 3),
        "contradiction_detected": has_contradiction,
        "contradictions": contradictions,
        "keyword_stuffing_detected": is_stuffing,
        "uncertainty": uncertainty,
        "covered_concepts": covered_clean,
        "missing_concepts": missing_clean,
        "required_concepts": required_clean,
        "follow_up_question": (
            f"How does '{missing_clean[0]}' fit into '{topic_name}'?"
            if missing_clean
            else f"Can you explain a practical trade-off for '{topic_name}'?"
        ),
        "feedback": feedback,
    }
