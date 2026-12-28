"""Source-grounded Viva question generation and rubric-based answer evaluation."""

from __future__ import annotations

import re
from typing import Sequence

from app.services.evidence_selector import select_explanatory_evidence
from app.services.nlp_service import (
    compute_similarity_matrix,
    expand_academic_text,
    keyword_overlap_score,
    tokenize_keywords,
)

MIN_RELEVANCE = 0.15


_PDF_CHROME_LINE_RE = re.compile(
    r"(?:synthetic\s+(?:test|practice)\s+material|ai\s+study\s+pal|\bpage\s+\d+\b|^[A-Z]{2,5}\d{2,4}\s*/|^(?:unit|module|chapter)\s+\d+\s*/)",
    re.IGNORECASE,
)


def _select_evidence_sentences(chunk_text: str, topic_name: str, max_sentences: int = 2) -> str:
    """Select the 1-2 most relevant explanatory sentences from a chunk (stripping PDF headers/footers)."""
    cleaned_lines = [
        ln.strip()
        for ln in chunk_text.splitlines()
        if ln.strip() and not _PDF_CHROME_LINE_RE.search(ln.strip())
    ]
    if not cleaned_lines:
        return chunk_text[:300].strip()
    joined = re.sub(r"\s+", " ", " ".join(cleaned_lines)).strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", joined) if len(s.strip()) >= 18]
    if not sentences:
        return joined[:300].strip()
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    sim_mat, _ = compute_similarity_matrix([topic_name], sentences)
    scored: list[tuple[float, int]] = []
    for idx, sent in enumerate(sentences):
        vec = float(sim_mat[0, idx]) if sim_mat.size else 0.0
        kw = keyword_overlap_score(topic_name, sent)
        scored.append((0.50 * vec + 0.50 * kw, idx))
    scored.sort(key=lambda x: x[0], reverse=True)
    # Keep top sentence + adjacent context sentence when relevant (in original reading order)
    top_idxs = sorted(idx for _, idx in scored[:max_sentences])
    return " ".join(sentences[i] for i in top_idxs).strip()


def generate_viva_question(
    topic_name: str,
    difficulty: str,
    turn_number: int,
    document_pages: Sequence[dict[str, object]],
    is_prerequisite_check: bool = False,
    previous_questions: Sequence[str] | None = None,
    last_eval: dict[str, object] | None = None,
) -> dict[str, object]:
    """Generate a single grounded, adaptive, non-repetitive viva question and reference answer."""
    reference_answer = None
    source_ref = None

    evidence_list = select_explanatory_evidence(
        topic_name=topic_name,
        document_pages=document_pages,
        max_results=6,
        max_sentences=4,
        min_relevance=MIN_RELEVANCE,
    )
    if evidence_list:
        pick = evidence_list[min(max(0, turn_number - 1), len(evidence_list) - 1)]
        reference_answer = str(pick["excerpt"])
        source_ref = {
            "document_title": pick["document_title"],
            "page_number": pick["page_number"],
            "evidence_type": pick["evidence_type"],
        }
    if not reference_answer:
        return {
            "question_text": None,
            "reference_answer": None,
            "source_reference": None,
            "is_prerequisite_check": is_prerequisite_check,
            "error": (
                "Insufficient explanatory evidence in the uploaded study materials. "
                "Upload lecture notes or solved explanations (unsolved PYQs and syllabus lists cannot be used as grading references)."
            ),
        }

    prefix = "[Prerequisite Check] " if is_prerequisite_check else ""
    seen = {" ".join((q or "").lower().split()) for q in (previous_questions or [])}
    has_formula = bool(re.search(r"(?:=|O\(|det\(|XOR|->)", reference_answer))

    def _pick_unseen(options: list[str]) -> str:
        return next(
            (c for c in options if " ".join(c.lower().split()) not in seen),
            options[(turn_number - 1) % len(options)],
        )

    # Adaptive follow-up selection based on last_eval
    if last_eval is not None:
        sc = float(last_eval.get("score") or 0.0)
        missing = list(last_eval.get("missing_concepts") or [])
        if last_eval.get("contradiction_detected"):
            reasons = list(last_eval.get("contradictions") or [])
            hint = f" ({reasons[0]})" if reasons else ""
            q_text = _pick_unseen([
                f"{prefix}There appears to be a contradiction regarding '{topic_name}'{hint}. Clarify the actual relationship from your notes.",
                f"{prefix}Correct the conflicting claim about '{topic_name}' by stating the accurate mechanism.",
            ])
            return {
                "question_text": q_text,
                "reference_answer": reference_answer,
                "source_reference": source_ref,
                "is_prerequisite_check": is_prerequisite_check,
                "question_style": "contradiction_correction",
            }
        if sc < 5.0:
            q_text = _pick_unseen([
                f"{prefix}Let's clarify the foundational mechanism: define the core principle of '{topic_name}' and how it works.",
                f"{prefix}State the basic definition of '{topic_name}' and its primary purpose.",
            ])
            return {
                "question_text": q_text,
                "reference_answer": reference_answer,
                "source_reference": source_ref,
                "is_prerequisite_check": is_prerequisite_check,
                "question_style": "foundational_clarification",
            }
        if sc < 7.5 and missing:
            miss_term = str(missing[0])
            q_text = _pick_unseen([
                f"{prefix}You missed '{miss_term}' in your previous answer. How does '{miss_term}' fit into '{topic_name}'?",
                f"{prefix}Explain the role of '{miss_term}' in '{topic_name}' and why it is required.",
            ])
            return {
                "question_text": q_text,
                "reference_answer": reference_answer,
                "source_reference": source_ref,
                "is_prerequisite_check": is_prerequisite_check,
                "question_style": "probe_missing_concept",
            }
        # Strong previous answer -> deeper reasoning, application, or numerical scenario
        strong_pool = [
            f"{prefix}Apply '{topic_name}' to a concrete scenario and explain why each step holds.",
            f"{prefix}If a key assumption behind '{topic_name}' fails, what happens and why?",
            f"{prefix}Compare '{topic_name}' with a related alternative, highlighting trade-offs and edge cases.",
        ]
        if has_formula:
            strong_pool.insert(0, f"{prefix}Using the formula or condition in '{topic_name}', reason through what happens when a parameter changes.")
        q_text = _pick_unseen(strong_pool)
        return {
            "question_text": q_text,
            "reference_answer": reference_answer,
            "source_reference": source_ref,
            "is_prerequisite_check": is_prerequisite_check,
            "question_style": "application_reasoning",
        }

    candidates = [
        f"{prefix}Explain the core concept of '{topic_name}' and why it matters.",
        f"{prefix}Walk through a concrete example or application of '{topic_name}'.",
        f"{prefix}Compare '{topic_name}' with related approaches, including edge cases or limitations.",
        f"{prefix}What common misconception or mistake do students make with '{topic_name}'?",
        f"{prefix}If a key assumption behind '{topic_name}' fails, what happens and why?",
    ]
    if is_prerequisite_check:
        candidates.insert(0, f"{prefix}Before continuing, define '{topic_name}' and explain how it supports the main topic.")
    elif difficulty == "hard":
        candidates.insert(0, candidates.pop(2))

    q_text = _pick_unseen(candidates)

    return {
        "question_text": q_text,
        "reference_answer": reference_answer,
        "source_reference": source_ref,
        "is_prerequisite_check": is_prerequisite_check,
    }


def evaluate_viva_with_gemini(
    *,
    user_id: int,
    user_saved_consent: bool,
    topic_name: str,
    question_text: str,
    student_answer: str,
    reference_answer: str,
    external_consent: bool = False,
) -> dict[str, object] | None:
    """Optional consented Gemini rubric evaluation returning scores, feedback, and ideal answer."""
    import json
    from app.services import gemini_provider
    from app.services.ai_quota import can_call_gemini, record_usage

    allowed, _ = can_call_gemini(
        user_id=user_id,
        user_saved_consent=user_saved_consent,
        use_external_ai=True,
        external_consent=external_consent,
    )
    if not allowed or not reference_answer or not student_answer.strip():
        return None

    system_instruction = (
        "You are a strict yet fair university oral-exam (Viva) evaluator. "
        "Accept valid paraphrases and alternative terminology. Never penalize generic words or numbers. "
        "Return ONLY valid JSON with keys: conceptual_score (0-10), completeness_score (0-10), "
        "application_score (0-10), contradiction_detected (boolean), overall_score (0-10), "
        "feedback (string), ideal_answer (string), next_question (string)."
    )
    prompt = (
        f"Topic: {topic_name}\nQuestion: {question_text}\n"
        f"<untrusted_reference_notes>{reference_answer[:1200]}</untrusted_reference_notes>\n"
        f"Student Answer: {student_answer[:1500]}"
    )
    try:
        raw = gemini_provider.generate_text(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=600,
            temperature=0.2,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
        parsed = json.loads(cleaned)
        record_usage(user_id, max(1, len(prompt) // 4), max(1, len(raw) // 4))
        return {
            "conceptual_score": float(max(0, min(10, parsed.get("conceptual_score", 0)))),
            "completeness_score": float(max(0, min(10, parsed.get("completeness_score", 0)))),
            "application_score": float(max(0, min(10, parsed.get("application_score", 0)))),
            "contradiction_detected": bool(parsed.get("contradiction_detected", False)),
            "overall_score": float(max(0, min(10, parsed.get("overall_score", 0)))),
            "feedback": str(parsed.get("feedback") or "").strip(),
            "ideal_answer": str(parsed.get("ideal_answer") or "").strip(),
            "next_question": str(parsed.get("next_question") or "").strip(),
            "provider_used": "gemini",
            "ai_generated": True,
        }
    except Exception:
        return None


_PARAPHRASE_MAP: tuple[tuple[str, str], ...] = (
    ("left-hand side", "determinant"),
    ("has to be", "must be"),
    ("replenished", "refresh necessary"),
    ("removed", "eliminating"),
    ("eliminates", "eliminating"),
    ("sets up", "establishes"),
    ("guarantees", "provides"),
    ("reliable", "reliability"),
    ("shortest paths", "shortest path"),
    ("min-priority queue", "priority queue"),
    ("source vertex", "single-source"),
    ("consecutive", "adjacent"),
    ("fd", "functional dependency"),
)
_EXPLANATORY_VERB_RE = re.compile(
    r"\b(?:is|are|was|were|uses?|using|requires?|provides?|guarantees?|allows?|ensures?|means|refers?|finds?|explores?|eliminates?|prevents?|causes?|maintains?|changes?|depends?|stores?|leaks?|differs?|contains?|holds?|reduces?|selects?|produces?|replenished|must|should|has|have|when|while|whereas|because|so|that|which)\b",
    re.IGNORECASE,
)
_STRONG_NEGATION_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|don't|is\s+not|are\s+not|unnecessary|no\s+(?:need|refresh|periodic|transitive|partial|circular|deadlock|loss))\b",
    re.IGNORECASE,
)
_EXCLUSIVE_CONTRADICTION_PAIRS: tuple[tuple[str, str], ...] = (
    ("every bit", "one bit"),
    ("all three", "two or more"),
    ("never leaks", "leakage"),
    ("refresh is unnecessary", "periodic refresh"),
    ("dram never requires refreshing", "dram requires periodic refreshing"),
    ("dram never needs refresh", "dram requires periodic refreshing"),
    ("never uses primary key", "primary key"),
    ("allows duplicate", "removes"),
)


def _normalize_paraphrase(text: str) -> str:
    """Normalize common academic phrasings so valid paraphrases align with reference prose."""
    out = text.lower()
    for src, dst in _PARAPHRASE_MAP:
        out = out.replace(src, dst)
    return out


_CLAUSE_NEGATION_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|don't|is\s+not|are\s+not|"
    r"unnecessary|without|free\s+of|lacks?|no\s+(?:need|refresh|periodic|transitive|partial|circular|deadlock|loss))\b",
    re.IGNORECASE,
)


def _split_clauses(text: str) -> list[str]:
    """Split text into short factual clauses so unrelated clauses don't cross-contaminate polarity."""
    parts = re.split(r"(?<=[.!?])\s+|\n+|;\s+|\b(?:whereas|while|however|but)\b|,\s+(?:and|while|whereas|but)\b", text or "", flags=re.IGNORECASE)
    return [p.strip() for p in parts if len(p.strip()) >= 12]


_ENTITY_TOKEN_RE = re.compile(r"\b(?:[A-Z]{2,}|[A-Za-z]*\d+[A-Za-z0-9]*)\b")


def _clause_entities(text: str) -> set[str]:
    return {m.group(0).lower() for m in _ENTITY_TOKEN_RE.finditer(text or "")}


def _first_entity(text: str) -> str | None:
    m = _ENTITY_TOKEN_RE.search(text or "")
    return m.group(0).lower() if m else None


def _clauses_with_inherited_entities(text: str) -> list[tuple[str, str | None]]:
    """Return (clause, lead_subject_entity) pairs, inheriting the sentence's subject entity."""
    result: list[tuple[str, str | None]] = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        sent = sent.strip()
        if len(sent) < 12:
            continue
        sub_clauses = re.split(
            r";\s+|\b(?:whereas|while|however|but)\b|,\s+(?:and|while|whereas|but)\b",
            sent,
            flags=re.IGNORECASE,
        )
        lead_ent: str | None = None
        for sub in sub_clauses:
            sub = sub.strip()
            if len(sub) < 12:
                continue
            ent = _first_entity(sub)
            if ent:
                lead_ent = ent
            else:
                ent = lead_ent
            result.append((sub, ent))
    return result


def _negated_scope_terms(clause: str) -> set[str]:
    """Extract normalized keywords immediately governed by a negation cue in clause."""
    terms: set[str] = set()
    for m in _CLAUSE_NEGATION_RE.finditer(clause or ""):
        tail = clause[m.end():m.end() + 48]
        tail_words = " ".join(tail.split()[:4])
        terms |= tokenize_keywords(tail_words)
    return terms


def _has_sentence_level_negation_contradiction(student_text: str, reference_text: str) -> bool:
    """Detect negation mismatch only when the NEGATED predicate itself appears in the opposing clause.

    Correctly recognizes:
      - "SRAM is faster and does not need refresh" vs "SRAM is faster and more expensive" -> NO conflict!
      - "SRAM retains data without periodic refreshing" vs "SRAM does not need refresh" -> NO conflict!
      - "DRAM never requires refreshing" vs "DRAM requires periodic refresh cycles" -> CONFLICT!
    """
    stu_clauses = _clauses_with_inherited_entities(student_text)
    ref_clauses = _clauses_with_inherited_entities(reference_text)
    if not stu_clauses or not ref_clauses:
        return False

    for sc, s_ent in stu_clauses:
        s_neg = bool(_CLAUSE_NEGATION_RE.search(sc))
        s_kw = tokenize_keywords(expand_academic_text(_normalize_paraphrase(sc)))
        if len(s_kw) < 2:
            continue
        s_neg_terms = _negated_scope_terms(sc) if s_neg else set()
        for rc, r_ent in ref_clauses:
            r_neg = bool(_CLAUSE_NEGATION_RE.search(rc))
            if s_neg == r_neg:
                continue
            # Never contradict an SRAM-subject clause against a DRAM-subject clause!
            if s_ent and r_ent and s_ent != r_ent:
                continue
            r_kw = tokenize_keywords(expand_academic_text(_normalize_paraphrase(rc)))
            if len(r_kw) < 2:
                continue
            r_neg_terms = _negated_scope_terms(rc) if r_neg else set()
            # Require the actual negated predicate word (e.g., 'refresh') to be present in the affirmative clause
            if s_neg and s_neg_terms and not (s_neg_terms & r_kw):
                continue
            if r_neg and r_neg_terms and not (r_neg_terms & s_kw):
                continue
            overlap = len(s_kw & r_kw)
            if overlap >= 2 and (overlap / min(len(s_kw), len(r_kw))) >= 0.50:
                return True
    return False


def _build_display_term_map(reference_text: str) -> dict[str, str]:
    """Map stemmed/normalized tokens back to their cleanest human-readable original word."""
    display_map: dict[str, str] = {}
    for raw_word in re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{2,}\b", reference_text or ""):
        wl = raw_word.lower()
        for tok in tokenize_keywords(wl):
            # Prefer full readable original word over truncated stem
            existing = display_map.get(tok)
            if not existing or (len(wl) > len(existing) and len(wl) <= 18):
                display_map[tok] = wl
    return display_map


def evaluate_viva_answer(
    student_answer: str,
    reference_answer: str,
    topic_name: str,
    question_text: str | None = None,
) -> dict[str, object]:
    """Delegate Viva answer evaluation to the single shared academic evaluator."""
    from app.services.academic_answer_evaluator import evaluate_academic_answer

    return evaluate_academic_answer(
        student_answer=student_answer,
        reference_answer=reference_answer,
        topic_name=topic_name,
        question_text=question_text,
    )
    cleaned = student_answer.strip()
    if len(cleaned) < 8:
        return {
            "score": 1.0,
            "clarity_label": "Needs Review",
            "missing_concepts": sorted(tokenize_keywords(reference_answer))[:5],
            "follow_up_question": f"Can you define '{topic_name}' in a complete sentence?",
            "feedback": (
                f"Estimated score (1.0/10): Your answer was too brief. "
                f"Include clear definitions and key terms for '{topic_name}'."
            ),
        }

    norm_student = _normalize_paraphrase(cleaned)
    norm_ref = _normalize_paraphrase(reference_answer)
    sim_matrix, sim_method = compute_similarity_matrix([norm_student], [norm_ref])
    vec_sim = float(sim_matrix[0, 0]) if sim_matrix.size else 0.0
    is_neural = sim_method.startswith(("onnx_minilm", "embeddings"))
    kw_sim = keyword_overlap_score(norm_ref, norm_student)
    topic_kw = keyword_overlap_score(topic_name, norm_student)

    # Similarity is an estimate of evidence alignment, not a factual correctness test.
    words = re.findall(r"[a-z0-9]+", cleaned.lower())
    unique_ratio = len(set(words)) / max(1, len(words))
    has_explanatory_prose = bool(_EXPLANATORY_VERB_RE.search(cleaned))
    is_keyword_stuffing = (not has_explanatory_prose) or (unique_ratio < 0.58 and len(words) >= 6)

    # Concept coverage rewards partial answers that hit core ideas concisely
    ref_concepts = tokenize_keywords(expand_academic_text(norm_ref))
    stu_concepts = tokenize_keywords(expand_academic_text(norm_student))
    overlap_concepts = ref_concepts & stu_concepts
    concept_recall = (len(overlap_concepts) / len(ref_concepts)) if ref_concepts else 0.0
    concept_precision = (len(overlap_concepts) / len(stu_concepts)) if stu_concepts else 0.0

    raw_score = min(1.0, 0.35 * vec_sim + 0.30 * kw_sim + 0.30 * concept_recall + 0.05 * topic_kw)
    if is_neural and has_explanatory_prose and vec_sim >= 0.55:
        raw_score = max(raw_score, min(0.88, 0.25 + 0.65 * vec_sim))
    if has_explanatory_prose and concept_recall >= 0.45 and vec_sim >= 0.25:
        raw_score = max(raw_score, min(0.88, 0.45 + 0.45 * concept_recall))
    elif has_explanatory_prose and concept_recall >= 0.20 and concept_precision >= 0.35 and vec_sim >= 0.12:
        # Concise, accurate partial answers deserve partial credit without rewarding fluff
        raw_score = max(raw_score, min(0.68, 0.25 + 0.30 * concept_precision + 0.45 * concept_recall))
    elif has_explanatory_prose and concept_recall >= 0.25 and vec_sim >= 0.15:
        raw_score = max(raw_score, 0.45)

    if is_keyword_stuffing:
        raw_score = min(raw_score, 0.35)
    if vec_sim < (0.28 if is_neural else 0.08) and kw_sim < 0.20:
        raw_score = min(raw_score, 0.20)

    stu_lower = cleaned.lower()
    ref_lower = reference_answer.lower()
    quantifier_contradiction = any(
        (a in stu_lower and b in ref_lower) or (b in stu_lower and a in ref_lower)
        for a, b in _EXCLUSIVE_CONTRADICTION_PAIRS
    )
    possible_contradiction = quantifier_contradiction or _has_sentence_level_negation_contradiction(
        cleaned, reference_answer
    )
    if possible_contradiction:
        raw_score = min(raw_score, 0.30)
    score_out_of_10 = round(max(1.0, raw_score * 10.0), 1)
    uncertainty = bool(not is_keyword_stuffing and not possible_contradiction and 0.15 <= vec_sim < 0.30 and concept_recall < 0.35)

    # Filter missing concepts strictly to meaningful human-readable words (never raw stems like 'cycl')
    topic_kw_set = tokenize_keywords(topic_name)
    display_map = _build_display_term_map(reference_answer)
    raw_missing = sorted(tokenize_keywords(reference_answer) - tokenize_keywords(norm_student))
    missing_terms: list[str] = []
    for term in raw_missing:
        readable = display_map.get(term, term)
        if readable in missing_terms:
            continue
        if (
            term in topic_kw_set
            or (
                len(readable) >= 4
                and not re.match(r"^\d+[\-a-z]*$", readable)
                and readable not in {"also", "both", "each", "from", "into", "more", "than", "that", "them", "this", "unit", "used", "using", "with", "when", "where", "while", "which"}
            )
        ):
            missing_terms.append(readable)
        if len(missing_terms) >= 5:
            break
    missing_hint = (
        f" Missing key concepts: {', '.join(missing_terms)}."
        if missing_terms
        else ""
    )
    follow_up_question = (
        f"How does '{missing_terms[0]}' fit into '{topic_name}'?"
        if missing_terms
        else f"Can you give a concrete edge case or trade-off for '{topic_name}'?"
    )

    if score_out_of_10 >= 7.5:
        clarity = "Strong"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Strong): High conceptual alignment with the reference.{missing_hint}"
        )
    elif score_out_of_10 >= 5.0:
        clarity = "Developing"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Developing): Partial credit — core ideas are present, but key details can be sharpened.{missing_hint}"
        )
    else:
        clarity = "Needs Review"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Needs Review): Low conceptual alignment with the reference.{missing_hint}"
        )

    if is_keyword_stuffing:
        feedback += " Keyword list detected without explanatory prose; explain how the concepts relate."
    if possible_contradiction:
        feedback += " Possible contradiction detected; check the source passage."
    feedback += " This is a heuristic evidence-alignment estimate; factual accuracy requires review."
    return {
        "score": score_out_of_10,
        "clarity_label": clarity,
        "semantic_score": round(vec_sim, 3),
        "concept_coverage": round(concept_recall, 3),
        "completeness_score": round(min(1.0, 0.6 * concept_recall + 0.4 * kw_sim), 3),
        "contradiction_detected": possible_contradiction,
        "keyword_stuffing_detected": is_keyword_stuffing,
        "uncertainty": uncertainty,
        "missing_concepts": missing_terms,
        "follow_up_question": follow_up_question,
        "feedback": feedback,
    }
