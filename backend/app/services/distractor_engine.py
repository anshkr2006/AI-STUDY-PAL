"""Intelligent Distractor Construction & Quality Validation Engine (Phase 8I.3A).

Enforces semantic-category compatibility, word-boundary relationship reversals,
singular/plural & acronym deduplication, and strict semantic-duplicate blocking.
Never pads with arbitrary sentence verbs or adjectives.
"""

from __future__ import annotations

import re
from typing import Any, Sequence

from app.services.academic_fact_extractor import AcademicFact
from app.services.nlp_service import expand_academic_text, keyword_overlap_score, tokenize_keywords

_JUNK_WORDS = frozenset(
    {
        "department", "university", "faculty", "semester", "chapter", "unit",
        "module", "page", "notes", "lecture", "material", "example", "worked",
        "against", "through", "between", "before", "after", "during", "across",
        "following", "each", "every", "both", "several", "various", "different",
        "using", "given", "below", "above", "called", "makes", "needs", "shows",
        "gives", "takes", "helps", "causes", "values", "number", "requires",
        "provides", "allows", "ensures", "prevents", "reduces", "increases",
        "separately", "frequently", "respectively", "exactly", "remaining",
        "commonly", "typically", "generally", "usually", "often", "sometimes",
        "always", "never", "already", "almost", "directly", "indirectly",
        "schedules", "minimizing", "making", "header", "processes", "bits",
        "time", "order", "state", "form", "data", "set", "way",
    }
)
_COURSE_CODE_RE = re.compile(r"^[a-z]{2,5}\d{2,4}[a-z]?$", re.IGNORECASE)
_GERUND_OR_VERB_LIKE_RE = re.compile(r"^[a-z]+(?:ing|izes|ises|ates|ifies)$")


def is_junk_option(text: str) -> bool:
    """Reject empty, course-code, metadata, or broken-fragment options."""
    s = (text or "").strip()
    if len(s) < 2:
        return True
    if _COURSE_CODE_RE.match(s):
        return True
    if s.lower() in _JUNK_WORDS:
        return True
    if any(k in s.lower() for k in ("page ", "department of", "lecture notes", "course material")):
        return True
    return False


def _are_semantically_equivalent(a: str, b: str) -> bool:
    """Detect singular/plural or acronym/full-form equivalents (e.g. TCP vs Transmission Control Protocol)."""
    al, bl = a.strip().lower(), b.strip().lower()
    if al == bl:
        return True
    if al.rstrip("s") == bl.rstrip("s") and len(al) >= 4:
        return True
    a_exp = tokenize_keywords(expand_academic_text(al))
    b_exp = tokenize_keywords(expand_academic_text(bl))
    if a_exp and b_exp and a_exp == b_exp:
        return True
    return False


def build_concept_distractors(
    correct_concept: str,
    facts: Sequence[AcademicFact],
    subject_facts: Sequence[AcademicFact] = (),
    *,
    target_category: str = "general_concept",
    count: int = 3,
) -> list[str]:
    """Select semantically compatible noun/concept distractors from topic & subject facts."""
    c_clean = correct_concept.strip(" :.")
    c_low = c_clean.lower()
    candidates: list[str] = []
    seen_list: list[str] = [c_clean]

    def _try_add(raw_cand: str, cand_cat: str, same_cat_only: bool) -> None:
        c = (raw_cand or "").strip(" :.")
        if not c or len(c) < 3 or len(c.split()) > 6:
            return
        if is_junk_option(c) or _GERUND_OR_VERB_LIKE_RE.match(c):
            return
        if same_cat_only and target_category != "general_concept" and cand_cat != target_category:
            return
        if any(_are_semantically_equivalent(c, s) for s in seen_list):
            return
        if c_low in c.lower() or c.lower() in c_low:
            return
        seen_list.append(c)
        candidates.append(c)

    # Pass 1: Same semantic category from topic facts + subject-wide facts
    for f in list(facts) + list(subject_facts):
        for cand in (f.concept, f.section_heading or "", *f.related_entities):
            _try_add(cand, f.semantic_category, same_cat_only=True)

    # Pass 2: Broader subject facts if same-category pool < count
    if len(candidates) < count:
        for f in list(facts) + list(subject_facts):
            for cand in (f.concept, f.section_heading or "", *f.related_entities):
                _try_add(cand, f.semantic_category, same_cat_only=False)

    target_words = len(c_clean.split())
    candidates.sort(key=lambda x: (abs(len(x.split()) - target_words), abs(len(x) - len(c_clean))))
    return candidates[:count]


def build_statement_distractors(
    correct_statement: str,
    fact: AcademicFact,
    other_facts: Sequence[AcademicFact],
) -> list[str]:
    """Build plausible false/reversed-relationship distractors with strict word boundaries."""
    distractors: list[str] = []
    seen: set[str] = {correct_statement.strip().lower()}

    # Strict word-boundary reversals prevent corrupting words like "atomicity" -> "multi-valuedity"
    reversals: list[tuple[str, str]] = [
        (r"\brequires\b", "does not require"),
        (r"\bensures?\b", "prevents"),
        (r"\bmiddle\b", "last"),
        (r"\bprior\b", "subsequent"),
        (r"\beliminates\b", "increases"),
        (r"\bprevents\b", "causes"),
        (r"\bguarantees\b", "cannot guarantee"),
        (r"\bavoids\b", "requires"),
        (r"\bconnection-oriented\b", "connectionless"),
        (r"\bconnectionless\b", "connection-oriented"),
        (r"\bretains\b", "loses"),
        (r"\bstores\b", "discards"),
        (r"\bbistable\b", "monostable"),
        (r"\bwithout periodic refreshing\b", "with mandatory periodic refreshing"),
        (r"\bwithout\b", "with mandatory"),
        (r"\bperiodic\b", "one-time"),
        (r"\bfaster than\b", "slower than"),
        (r"\bfaster\b", "slower"),
        (r"\bslower\b", "faster"),
        (r"\bhigher\b", "lower"),
        (r"\blower\b", "higher"),
        (r"\bsmallest\b", "largest"),
        (r"\blargest\b", "smallest"),
        (r"\bfixed-size\b", "variable-size"),
        (r"\bvariable-size\b", "fixed-size"),
        (r"\bfixed\b", "random"),
        (r"\bcircular\b", "random"),
        (r"\bat most one\b", "at least two"),
        (r"\bnon-negative\b", "negative"),
        (r"\bsuperkey\b", "non-prime attribute"),
        (r"\batomic\b", "multi-valued"),
        (r"\bserializability\b", "deadlock freedom"),
        (r"\belastic\b", "perfectly inelastic"),
        (r"\breliable\b", "unreliable"),
        (r"\bordered\b", "unordered"),
        (r"\bsorted\b", "unsorted"),
        (r"\blogarithmic\b", "quadratic"),
        (r"\bhalves\b", "doubles"),
        (r"\bminimizing\b", "maximizing"),
        (r"\bfairness\b", "starvation"),
        (r"\bsequentially\b", "randomly"),
        (r"\bnever decreases\b", "always decreases"),
        (r"\bdecreases\b", "increases"),
        (r"\bincreases\b", "decreases"),
        (r"\breduces?\b", "increases"),
        (r"\blate\b", "early"),
        (r"\bcontinuous\b", "infrequent"),
        (r"\breversible\b", "irreversible"),
        (r"\birreversible\b", "reversible"),
        (r"\bmaximum\b", "minimum"),
        (r"\bassigns\b", "withholds"),
        (r"\bin place\b", "with O(n) auxiliary space"),
        (r"\bdoubling\b", "halving"),
        (r"\bearly\b", "delayed"),
        (r"O\(n log n\)", "O(n^2)"),
        (r"O\(n\^2\)", "O(1)"),
        (r"O\(n\)", "O(1)"),
    ]
    base = correct_statement.strip()
    for pat, dst in reversals:
        mutated = re.sub(pat, dst, base, count=1, flags=re.IGNORECASE)
        ml = mutated.lower()
        if mutated != base and ml not in seen:
            seen.add(ml)
            distractors.append(mutated)
        if len(distractors) >= 3:
            break

    # Cross-fact property/definition swaps from other facts (or entity swaps within the same topic)
    for other in other_facts:
        if len(distractors) >= 3:
            break
        if other.base_fact_id == fact.base_fact_id:
            continue
        if other.concept and fact.concept and other.concept.lower() != fact.concept.lower():
            if other.definition and other.predicate_verb and len(other.definition) >= 18:
                swapped = f"{fact.concept} {other.predicate_verb} {other.definition}."
                if swapped.lower() not in seen:
                    seen.add(swapped.lower())
                    distractors.append(swapped)
            elif other.supporting_evidence and re.search(rf"\b{re.escape(other.concept)}\b", other.supporting_evidence):
                swapped = re.sub(rf"\b{re.escape(other.concept)}\b", fact.concept, other.supporting_evidence, count=1)
                if swapped.lower() not in seen and swapped != base:
                    seen.add(swapped.lower())
                    distractors.append(swapped)

    return distractors[:3]


def validate_generated_mcq(
    q_obj: dict[str, Any],
    *,
    topic_name: str,
    requested_difficulty: str,
    seen_norm_stems: set[str],
    seen_base_facts: set[str],
    seen_objectives: set[str],
) -> tuple[bool, str | None]:
    """Run strict academic quality validation. Returns (is_valid, rejection_reason)."""
    stem = str(q_obj.get("question_text") or "").strip()
    if len(stem) < 16:
        return False, "stem_too_short"

    # Strict difficulty contract: no silent downgrades or upgrades
    actual_diff = str(q_obj.get("cognitive_level") or q_obj.get("difficulty") or "").lower()
    if actual_diff != requested_difficulty.lower():
        return False, "difficulty_mismatch"

    options = q_obj.get("options")
    if not isinstance(options, list) or len(options) != 4:
        return False, "invalid_option_count"

    cleaned_opts = [str(o).strip() for o in options]
    if any(not o or is_junk_option(o) for o in cleaned_opts):
        return False, "junk_distractor"

    # Reject duplicate or semantically equivalent options
    for i in range(4):
        for j in range(i + 1, 4):
            if _are_semantically_equivalent(cleaned_opts[i], cleaned_opts[j]):
                return False, "duplicate_or_equivalent_options"

    c_idx = q_obj.get("correct_index")
    if not isinstance(c_idx, int) or not (0 <= c_idx <= 3):
        return False, "invalid_correct_index"

    expl = str(q_obj.get("explanation") or "").strip()
    if len(expl) < 20:
        return False, "missing_explanation"

    norm_stem = re.sub(r"^\[[^\]]+\]\s*", "", stem.lower())
    norm_stem = re.sub(r"\s+", " ", norm_stem).strip()
    if norm_stem in seen_norm_stems:
        return False, "duplicate_stem"

    base_fact = str(q_obj.get("base_fact_id") or "")
    if base_fact and base_fact in seen_base_facts:
        return False, "repeated_source_fact"

    obj_key = str(q_obj.get("learning_objective") or "").strip().lower()
    if obj_key and obj_key in seen_objectives:
        return False, "duplicate_learning_objective"

    src_ref = q_obj.get("source_reference") or {}
    sec_h = str(src_ref.get("section_heading") or "")
    if (
        keyword_overlap_score(topic_name, stem + " " + expl + " " + sec_h) < 0.10
        and len(tokenize_keywords(topic_name) & tokenize_keywords(stem + " " + expl + " " + sec_h)) == 0
    ):
        return False, "low_topic_relevance"

    return True, None
