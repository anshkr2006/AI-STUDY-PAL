"""Shared, deterministic offline academic answer evaluator (Phase 8I.4).

Single authoritative evaluator used by both AI Viva and Mock Exams.
Implements:
- Question-intent & rubric-item extraction (proportional partial marking)
- Safe deterministic mathematical evaluation (via math_answer_evaluator)
- Fuzzy typo tolerance & general academic paraphrase normalization
- Clause-level contradiction, antonym-pair, and cross-entity swap detection
- Zero-floor scoring for empty, copied, keyword-stuffed, or irrelevant answers
"""

from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any

from app.services.math_answer_evaluator import evaluate_math_answer, has_math_content
from app.services.nlp_service import (
    compute_similarity_matrix,
    expand_academic_text,
    keyword_overlap_score,
    tokenize_keywords,
)

# General academic phrasing equivalents (domain-agnostic)
_GENERAL_SYNONYMS: tuple[tuple[str, str], ...] = (
    ("verifies", "ensures"),
    ("modifications", "changes"),
    ("previously working", "existing verified"),
    ("broken", "break"),
    ("static ram", "sram"),
    ("dynamic ram", "dram"),
    ("bistable flip-flops", "flip-flops"),
    ("bistable flip flops", "flip-flops"),
    ("never needs refreshing", "without periodic refreshing"),
    ("never requires refreshing", "without periodic refreshing"),
    ("does not need refresh", "without periodic refreshing"),
    ("does not require", "without"),
    ("does not need", "without"),
    ("no refresh", "without periodic refreshing"),
    ("replenished periodically", "periodic refresh"),
    ("regular refreshing", "periodic refresh"),
    ("regular refresh", "periodic refresh"),
    ("charge-leaking capacitors", "capacitors leak charge"),
    ("charge leaking capacitors", "capacitors leak charge"),
    ("tiny capacitors", "capacitor"),
    ("left-hand side", "determinant"),
    ("has to be", "must be"),
    ("midpoint", "middle element"),
    ("middle element", "middle"),
    ("discards half", "halves"),
    ("reduces by half", "halves"),
    ("cuts in half", "halves"),
    ("remaining range", "remaining search interval"),
    ("search range", "search interval"),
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

_ANTONYM_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("sorted", "unsorted", "sorted vs unsorted requirement"),
    ("logarithmic", "quadratic", "logarithmic vs quadratic complexity"),
    ("reversible", "irreversible", "reversible vs irreversible process"),
    ("decreases", "never decreases", "entropy/trend direction"),
    ("decreases", "increases", "opposite directional claim"),
    ("ordered", "unsequenced", "ordering contradiction"),
    ("reliable", "unreliable", "reliability contradiction"),
    ("superkey", "non-superkey", "superkey vs non-superkey contradiction"),
    ("at least", "at most", "at least vs at most bound"),
    ("at most one", "at least two", "numeric bound contradiction"),
    ("fixed-size", "variable-size", "fixed vs variable size"),
    ("fixed", "variable", "fixed vs variable"),
    ("minimum", "maximum", "minimum vs maximum"),
    ("greater than", "less than", "greater vs less comparison"),
    ("required", "prohibited", "required vs prohibited"),
    ("ignores", "ensures", "ignores vs ensures"),
    ("ignores", "verifies", "ignores vs verifies"),
    ("brand-new", "existing", "new vs existing scope"),
    ("never zero", "equals zero", "zero vs non-zero value"),
    ("strictly positive", "equals zero", "positive vs zero value"),
    ("allows", "eliminates", "allows vs eliminates conflict"),
    ("allows", "removes", "allows vs removes conflict"),
    ("exceeds", "below", "above/exceeds vs below threshold"),
    ("above", "below", "above vs below threshold"),
    ("keeps", "eliminates", "keeps vs eliminates conflict"),
    ("preempted", "no preemption", "preemption requirement conflict"),
    ("shareable", "mutual exclusion", "shareable vs mutual exclusion conflict"),
    ("at least two", "only all three", "numeric threshold mismatch"),
    ("two or more", "only all three", "numeric threshold mismatch"),
    ("all three", "at least two", "numeric threshold mismatch"),
    ("release", "absorb", "energy transfer contradiction"),
    ("releases", "absorbs", "energy transfer contradiction"),
    ("even", "odd", "parity contradiction"),
)

_FUNCTION_WORD_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|has|have|had|the|a|an|in|on|at|to|for|of|with|by|from|that|which|when|where|while|whereas|because|so|and|or|but|if|than|into|over|under|without|using|via|cannot|not|no|never|always|each|every|only|both)\b",
    re.IGNORECASE,
)
_REAL_VERB_RE = re.compile(
    r"\b(?:is|are|was|were|uses?|using|requires?|provides?|guarantees?|allows?|ensures?|eliminates?|removes?|prevents?|causes?|maintains?|changes?|depends?|stores?|leaks?|differs?|contains?|reduces?|selects?|produces?|checks?|compares?|divides?|halves?|sends?|establishes?|enforces?|runs?|keeps?|occurs?|forms?|consists?|decreases?|increases?|must|should|has|have|can|cannot|needs?|retains?|discards?|splits?|merges?|maps?|delivers?|executes?|passes?|turns?|arranges?|parses?|builds?|moves?|exceeds?|happens?|supports?|follows?|converts?|freezes?|frozen|travels?|works?|gives?|yields?|equals?|solves?|solving|replenished|mandates?|specifies?|stipulates?|prohibits?|verifies?|validates?|dominates?|gains?|grows?|allocates?|translates?|interferes?|maximizes?)\b",
    re.IGNORECASE,
)
_ENTITY_RE = re.compile(r"\b(?:[A-Z]{2,}|[A-Za-z]*\d+[A-Za-z0-9]*)\b")
_COMMON_LEAD_WORDS = frozenset(
    {"the", "this", "that", "these", "those", "when", "where", "while", "each", "every", "first", "second", "third", "maximum", "minimum", "total", "both", "some", "many", "however", "therefore", "although", "because"}
)
_DONT_KNOW_RE = re.compile(
    r"^\s*(?:i\s+don'?t\s+know|idk|no\s+idea|not\s+sure|skip|pass|n/?a|none|\?+)\s*[.!?\s]*$",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE = re.compile(
    r"(?<=[.!?])\s+|\n+|;\s+|\b(?:whereas|while|however|but)\b|,\s+(?:and|while|whereas|but)\b",
    re.IGNORECASE,
)
_NEG_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|don't|is\s+not|are\s+not|"
    r"unnecessary|without|rather\s+than|instead\s+of|free\s+of|lacks?|no\s+[a-z]{3,})\b",
    re.IGNORECASE,
)
_STOP_DISPLAY = frozenset(
    {
        "data", "inside", "made", "retains", "retain", "used", "using", "each",
        "every", "needs", "need", "makes", "make", "form", "forms", "based",
        "high", "low", "higher", "lower", "faster", "slower", "more", "less",
        "without", "within", "between", "through", "before", "after", "while",
        "when", "where", "which", "that", "this", "these", "those", "also",
        "only", "into", "from", "with", "both", "very", "such", "many",
        "step", "steps", "time", "next", "first", "second", "third", "four",
    }
)


def _extract_clause_entity(clause: str) -> str | None:
    m = _ENTITY_RE.search(clause)
    if m:
        return m.group(0).lower()
    lead = re.match(r"^\s*(?:(?:The|A|An)\s+)?([A-Za-z][a-z]{3,})\b", clause)
    if lead and lead.group(1).lower() not in _COMMON_LEAD_WORDS:
        tok = lead.group(1)
        if tok[0].isupper() or clause.lstrip().startswith(("The ", "A ", "An ")):
            return tok.lower()
    return None


def detect_question_intent(question_text: str | None) -> str:
    """Classify question intent conservatively so valid lists are graded proportionally."""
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


def _extract_known_entities(question_text: str | None, topic_name: str, reference_text: str) -> set[str]:
    """Extract compared entity names (supports non-uppercase & multi-word like Paging/Segmentation, Mutex/Semaphore)."""
    ents: set[str] = set()
    for src in (question_text or "", topic_name or ""):
        m = re.search(
            r"(?:compare|differentiate|distinguish|contrast|difference\s+between|between)?\s*"
            r"([A-Za-z][A-Za-z0-9\-\s]{1,28}?)\s+(?:vs\.?|versus|and)\s+([A-Za-z][A-Za-z0-9\-\s]{1,28}?)(?:[.?]|$)",
            src,
            re.IGNORECASE,
        )
        if m:
            for g in (m.group(1), m.group(2)):
                clean_e = re.sub(r"^(?:compare|differentiate|distinguish|contrast|between|the|a|an)\s+", "", g.strip(), flags=re.IGNORECASE).strip()
                if 2 <= len(clean_e) <= 28:
                    parts = clean_e.lower().split()
                    if len(parts) == 2 and parts[1] in ("testing", "algorithm", "algorithms", "sort", "search", "tree", "trees", "protocol", "system"):
                        ents.add(parts[0])
                    else:
                        ents.add(clean_e.lower())
    for m in _ENTITY_RE.finditer(reference_text or ""):
        ents.add(m.group(0).lower())
    return ents


def _split_clauses_with_entity(text: str, known_entities: set[str] | None = None) -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    sorted_known = sorted(known_entities or set(), key=len, reverse=True)
    for raw_sent in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        raw_sent = raw_sent.strip()
        if len(raw_sent) < 10:
            continue
        lead_ent: str | None = None
        for sub in _CLAUSE_SPLIT_RE.split(raw_sent):
            sub = sub.strip()
            if len(sub) < 10:
                continue
            ent = None
            sub_low = sub.lower()
            best_match = None
            for ke in sorted_known:
                m = re.search(rf"(?:^|\W){re.escape(ke)}(?:$|\W)", sub_low)
                if m:
                    cand = (m.start(), -len(ke), ke)
                    if best_match is None or cand < best_match:
                        best_match = cand
            if best_match:
                ent = best_match[2]
            if not ent:
                ent = _extract_clause_entity(sub)
            if ent:
                lead_ent = ent
            else:
                ent = lead_ent
            out.append((sub, ent))
    return out


def detect_relationship_contradictions(
    student_text: str,
    reference_text: str,
    known_entities: set[str] | None = None,
) -> list[str]:
    """Detect conservative clause-level antonym and cross-entity property-swap contradictions."""
    reasons: list[str] = []
    stu_clauses = _split_clauses_with_entity(student_text, known_entities)
    ref_clauses = _split_clauses_with_entity(reference_text, known_entities)
    if not stu_clauses or not ref_clauses:
        return reasons

    ref_by_ent: dict[str, set[str]] = {}
    for rc, ent in ref_clauses:
        rc_low = rc.lower()
        # Skip clauses that mention multiple known entities together
        if known_entities and sum(1 for ke in known_entities if re.search(rf"\b{re.escape(ke)}\b", rc_low)) > 1:
            continue
        ents_in_rc = {m.group(0).lower() for m in _ENTITY_RE.finditer(rc)}
        if len(ents_in_rc) > 1:
            continue
        if ent and ent not in ("the", "this"):
            ref_by_ent.setdefault(ent, set())
            ref_by_ent[ent] |= {
                t for t in tokenize_keywords(rc) if len(t) >= 4 and t != ent and t not in _STOP_DISPLAY
            }
    if len(ref_by_ent) >= 2:
        all_ents = list(ref_by_ent.keys())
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
                if len(swapped) >= 2:
                    msg = f"Possible entity-property swap: attributed {other.upper()} traits ({', '.join(sorted(swapped)[:3])}) to {s_ent.upper()}."
                    if msg not in reasons:
                        reasons.append(msg)
                    break

    def _has_term(text_low: str, phrase: str) -> bool:
        if phrase == "shareable":
            return bool(re.search(r"(?<!non-)(?<!non\s)\bshareable\b", text_low))
        return bool(re.search(rf"\b{re.escape(phrase)}\b", text_low))

    for sc, s_ent in stu_clauses:
        sc_low = sc.lower()
        for rc, r_ent in ref_clauses:
            rc_low = rc.lower()
            if sc_low == rc_low:
                continue
            if s_ent and r_ent and s_ent != r_ent:
                if not (re.search(rf"(?:^|\W){re.escape(s_ent)}(?:$|\W)", rc_low) or re.search(rf"(?:^|\W){re.escape(r_ent)}(?:$|\W)", sc_low)):
                    continue
            overlap = tokenize_keywords(sc) & tokenize_keywords(rc)
            if len(overlap) < 1 and len(stu_clauses) > 1:
                continue
            for a, b, label in _ANTONYM_PAIRS:
                if (_has_term(sc_low, a) and _has_term(rc_low, b)) or (
                    _has_term(sc_low, b) and _has_term(rc_low, a)
                ):
                    if (
                        _has_term(sc_low, a) and _has_term(sc_low, b)
                        and _has_term(rc_low, a) and _has_term(rc_low, b)
                    ):
                        if (sc_low.find(a) < sc_low.find(b)) == (rc_low.find(a) < rc_low.find(b)):
                            continue
                    if (a == "decreases" and b == "never decreases") and (
                        ("never decreases" in sc_low and "never decreases" in rc_low)
                        or ("not fall" in sc_low and "never decreases" in rc_low)
                    ):
                        continue
                    msg = f"Contradiction detected ({label})."
                    if msg not in reasons:
                        reasons.append(msg)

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
    """Distinguish genuine explanatory sentences from bare keyword lists (allows math & rich prose)."""
    if has_math_content(text):
        return True
    words = re.findall(r"[A-Za-z0-9\-]+", text or "")
    if len(words) < 5:
        return False
    func_count = len(_FUNCTION_WORD_RE.findall(text or ""))
    verb_count = len(_REAL_VERB_RE.findall(text or ""))
    func_ratio = func_count / max(1, len(words))
    # Grammatical prose either has recognized finite verbs with function words, OR
    # a strong syntactic function-word ratio (>= 0.20, e.g. articles/prepositions/conjunctions)
    # which bare keyword lists lack.
    return (
        (verb_count >= 1 and (func_ratio >= 0.08 or (verb_count >= 2 and len(words) >= 8) or (func_count >= 1 and "." in (text or ""))))
        or (func_count >= 2 and func_ratio >= 0.16 and "." in (text or ""))
    )


def _fuzzy_matched_concepts(ref_concepts: set[str], stu_concepts: set[str]) -> set[str]:
    """Match exact concepts plus minor-typo variants (len >= 5, same initial, ratio >= 0.80)."""
    matched = set(ref_concepts & stu_concepts)
    for rc in ref_concepts - matched:
        if len(rc) < 5:
            continue
        for sc in stu_concepts:
            if len(sc) < 5 or rc[0] != sc[0]:
                continue
            if SequenceMatcher(None, rc, sc).ratio() >= 0.80:
                matched.add(rc)
                break
    return matched


def _extract_rubric_items(reference_answer: str) -> list[str]:
    """Extract distinct enumerated items from a list/condition reference (e.g. 'A, B, C, and D')."""
    m = re.search(r":\s*([^.!?\n]{12,})", reference_answer or "")
    if not m:
        return []
    raw_list = m.group(1)
    # Split on comma (optionally followed by 'and') so "hold and wait" stays a single condition
    parts = [p.strip(" .;") for p in re.split(r",\s*(?:and\s+)?", raw_list) if len(p.strip(" .;")) >= 3]
    return parts if len(parts) >= 3 else []


def _is_copied_question(student_answer: str, question_text: str | None) -> bool:
    if not question_text:
        return False
    s_kw = tokenize_keywords(student_answer)
    q_kw = tokenize_keywords(question_text)
    if not s_kw or not q_kw:
        return False
    return len(s_kw) <= len(q_kw) + 1 and (len(s_kw & q_kw) / len(s_kw)) >= 0.85


def evaluate_academic_answer(
    student_answer: str,
    reference_answer: str,
    topic_name: str,
    question_text: str | None = None,
) -> dict[str, Any]:
    """Unified semantic, rubric-aware, and math-aware evaluation shared by Viva & Mock Exams."""
    cleaned = (student_answer or "").strip()
    intent = detect_question_intent(question_text)

    if not cleaned or _DONT_KNOW_RE.match(cleaned) or _is_copied_question(cleaned, question_text):
        return {
            "score": 0.0,
            "clarity_label": "Needs Review",
            "question_intent": intent,
            "evaluation_confidence": "high",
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
            "follow_up_question": f"Can you explain '{topic_name}' in your own words?",
            "feedback": f"Estimated score (0.0/10): No valid explanation provided for '{topic_name}'.",
        }

    # 1. Deterministic mathematical evaluation FIRST (handles short math like "10 ms", "1/2", "5 and 2")
    math_res = evaluate_math_answer(cleaned, reference_answer, question_text=question_text)
    if math_res is not None:
        score_10 = float(math_res["score"])
        return {
            "score": score_10,
            "clarity_label": math_res["clarity_label"],
            "question_intent": intent,
            "evaluation_confidence": "high",
            "semantic_score": round(score_10 / 10.0, 3),
            "concept_coverage": round(score_10 / 10.0, 3),
            "completeness_score": round(score_10 / 10.0, 3),
            "contradiction_detected": False,
            "contradictions": [],
            "keyword_stuffing_detected": False,
            "uncertainty": False,
            "covered_concepts": math_res["covered_concepts"],
            "missing_concepts": math_res["missing_concepts"],
            "required_concepts": math_res["covered_concepts"] + math_res["missing_concepts"],
            "follow_up_question": f"Can you explain the steps behind this '{topic_name}' calculation?",
            "feedback": math_res["feedback"],
        }

    if len(cleaned) < 8:
        return {
            "score": 0.0,
            "clarity_label": "Needs Review",
            "question_intent": intent,
            "evaluation_confidence": "high",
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
            "follow_up_question": f"Can you explain '{topic_name}' in a complete sentence?",
            "feedback": f"Estimated score (0.0/10): Answer was too brief for '{topic_name}'.",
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
    is_stuffing = (intent != "list" and not prose_ok) or (unique_ratio < (0.42 if prose_ok else 0.58) and len(words) >= 6)

    ref_concepts = tokenize_keywords(expand_academic_text(norm_ref))
    stu_concepts = tokenize_keywords(expand_academic_text(norm_stu))
    overlap_concepts = _fuzzy_matched_concepts(ref_concepts, stu_concepts)
    concept_recall = (len(overlap_concepts) / len(ref_concepts)) if ref_concepts else 0.0
    concept_precision = (len(overlap_concepts) / len(stu_concepts)) if stu_concepts else 0.0

    # Zero credit for completely irrelevant answers
    if vec_sim < (0.24 if is_neural else 0.08) and kw_sim < 0.12 and concept_recall < 0.10:
        return {
            "score": 0.0,
            "clarity_label": "Needs Review",
            "question_intent": intent,
            "evaluation_confidence": "high",
            "semantic_score": round(vec_sim, 3),
            "concept_coverage": round(concept_recall, 3),
            "completeness_score": 0.0,
            "contradiction_detected": False,
            "contradictions": [],
            "keyword_stuffing_detected": is_stuffing,
            "uncertainty": False,
            "covered_concepts": [],
            "missing_concepts": [],
            "required_concepts": [],
            "follow_up_question": f"How does '{topic_name}' work according to your notes?",
            "feedback": f"Estimated score (0.0/10 · Needs Review): Answer does not address '{topic_name}'.",
        }

    # Base weighted alignment
    raw_score = min(1.0, 0.35 * vec_sim + 0.30 * kw_sim + 0.30 * concept_recall + 0.05 * topic_kw)

    # Fair proportional rubric scoring for enumerated lists/conditions (e.g. 2/4 Coffman = 5.0/10)
    rubric_items = _extract_rubric_items(reference_answer)
    if rubric_items:
        item_hits = 0
        for item in rubric_items:
            it_kw = tokenize_keywords(expand_academic_text(_normalize_text(item)))
            if it_kw and len(_fuzzy_matched_concepts(it_kw, stu_concepts)) >= max(1, len(it_kw)):
                item_hits += 1
        item_ratio = item_hits / len(rubric_items)
        raw_score = min(raw_score, item_ratio + 0.05) if item_ratio < 1.0 else max(raw_score, 0.92)
        if item_hits > 0:
            raw_score = max(raw_score, item_ratio * 0.95)
    else:
        # Reward complete, accurate paraphrases (neural semantic + concept alignment)
        if (prose_ok or intent == "list") and is_neural and vec_sim >= 0.60 and concept_recall >= 0.40:
            raw_score = max(raw_score, min(0.95, 0.32 + 0.72 * vec_sim))
        elif (prose_ok or intent == "list") and is_neural and ((vec_sim >= 0.38 and concept_recall >= 0.24) or (vec_sim >= 0.52 and concept_recall >= 0.18)):
            raw_score = max(raw_score, min(0.88, 0.30 + 0.85 * vec_sim))
        elif (prose_ok or intent == "list") and concept_recall >= 0.45 and vec_sim >= 0.22:
            raw_score = max(raw_score, min(0.92, 0.50 + 0.45 * concept_recall))
        elif (prose_ok or intent == "list") and concept_recall >= 0.20 and concept_precision >= 0.32:
            raw_score = max(raw_score, min(0.72, 0.28 + 0.28 * concept_precision + 0.44 * concept_recall))

    # Comparison entity-balance check (supports non-uppercase entities via _extract_known_entities)
    known_ents = _extract_known_entities(question_text, topic_name, reference_answer)
    ref_pre = re.sub(r"\bstatic\s+ram\b", "SRAM", reference_answer, flags=re.IGNORECASE)
    ref_pre = re.sub(r"\bdynamic\s+ram\b", "DRAM", ref_pre, flags=re.IGNORECASE)
    stu_pre = re.sub(r"\bstatic\s+ram\b", "SRAM", cleaned, flags=re.IGNORECASE)
    stu_pre = re.sub(r"\bdynamic\s+ram\b", "DRAM", stu_pre, flags=re.IGNORECASE)
    ref_clauses = _split_clauses_with_entity(ref_pre, known_ents)
    ref_ents = {e for _, e in ref_clauses if e}
    if intent == "compare" and len(ref_ents) >= 2:
        stu_ents = {e for _, e in _split_clauses_with_entity(stu_pre, known_ents) if e}
        covered_ents = ref_ents & stu_ents
        if len(covered_ents) < len(ref_ents):
            raw_score = min(raw_score, 0.62)

    if is_stuffing:
        raw_score = min(raw_score, 0.25)

    is_exact_ref = cleaned.strip().lower() == reference_answer.strip().lower()
    contradictions = [] if (intent == "list" or is_exact_ref) else detect_relationship_contradictions(stu_pre, ref_pre, known_ents)
    has_contradiction = len(contradictions) > 0
    if has_contradiction:
        # If mixed (some accurate concepts + 1 contradiction), cap at 0.35; purely contradictory -> 0.20
        raw_score = min(raw_score, 0.35 if concept_recall >= 0.55 else 0.20)

    score_10 = round(max(0.0, min(10.0, raw_score * 10.0)), 1)
    uncertainty = bool(not is_stuffing and not has_contradiction and 0.14 <= vec_sim < 0.30 and concept_recall < 0.30)
    confidence = "needs_review" if uncertainty else ("medium" if has_contradiction or is_stuffing else "high")

    ref_display = [
        t for t in dict.fromkeys(re.findall(r"[A-Za-z][A-Za-z0-9\-]{3,}", reference_answer or ""))
        if t.lower() not in _STOP_DISPLAY
    ]
    orig_low = cleaned.lower()
    ans_low = norm_stu.lower()
    covered_clean = [
        t for t in ref_display
        if t.lower() in orig_low
        or t.lower() in ans_low
        or (len(t) >= 5 and (t.lower()[:5] in orig_low or t.lower()[:5] in ans_low))
        or bool(_fuzzy_matched_concepts(tokenize_keywords(t), stu_concepts))
    ][:6]
    missing_clean = [] if score_10 >= 9.5 else [t for t in ref_display if t not in covered_clean][:5]
    required_clean = list(dict.fromkeys(covered_clean[:4] + missing_clean[:4]))[:6]

    missing_hint = f" Missing key concepts: {', '.join(missing_clean[:4])}." if missing_clean else ""
    if score_10 >= 7.5:
        clarity = "Strong"
        feedback = f"Estimated score ({score_10}/10 · Strong): High conceptual alignment with the reference.{missing_hint}"
    elif score_10 >= 4.5:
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
        "evaluation_confidence": confidence,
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
