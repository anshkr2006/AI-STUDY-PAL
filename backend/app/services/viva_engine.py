"""Source-grounded Viva question generation and rubric-based answer evaluation."""

from __future__ import annotations

import re
from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    expand_academic_text,
    keyword_overlap_score,
    tokenize_keywords,
)
from app.services.syllabus_analyzer import is_assignment_or_question_chunk

MIN_RELEVANCE = 0.15


def generate_viva_question(
    topic_name: str,
    difficulty: str,
    turn_number: int,
    document_pages: Sequence[dict[str, object]],
    is_prerequisite_check: bool = False,
) -> dict[str, object]:
    """Generate a single grounded viva question and reference answer."""
    chunks = chunk_document_pages(document_pages, chunk_size=750, overlap=100)
    reference_answer = None
    source_ref = None

    if chunks:
        sim_matrix, _ = compute_similarity_matrix([topic_name], [c.text for c in chunks])
        ranked = sorted(
            [(float(sim_matrix[0, i]), i) for i, chunk in enumerate(chunks)
             if 0.55 * float(sim_matrix[0, i]) + 0.45 * keyword_overlap_score(topic_name, chunk.text) >= MIN_RELEVANCE
             and not is_assignment_or_question_chunk(chunk.document_title, chunk.text)],
            key=lambda x: x[0],
            reverse=True,
        )
        if ranked:
            pick_idx = ranked[min(turn_number - 1, len(ranked) - 1)][1]
            chosen = chunks[pick_idx]
            reference_answer = chosen.text[:500].strip()
            source_ref = {
                "document_title": chosen.document_title,
                "page_number": chosen.page_number,
            }
    if not reference_answer:
        return {"question_text": None, "reference_answer": None, "source_reference": None,
                "is_prerequisite_check": is_prerequisite_check,
                "error": "Insufficient relevant evidence in the uploaded study materials."}

    prefix = "[Prerequisite Check] " if is_prerequisite_check else ""
    if turn_number == 1:
        q_text = f"{prefix}Explain the core concept of '{topic_name}' and why it matters."
    elif difficulty == "hard":
        q_text = f"{prefix}Compare '{topic_name}' with related approaches, including edge cases or limitations."
    elif is_prerequisite_check:
        q_text = f"{prefix}Before continuing, define '{topic_name}' and explain how it supports the main topic."
    else:
        q_text = f"{prefix}Walk through a concrete example or application of '{topic_name}'."

    return {
        "question_text": q_text,
        "reference_answer": reference_answer,
        "source_reference": source_ref,
        "is_prerequisite_check": is_prerequisite_check,
    }


_PARAPHRASE_MAP: tuple[tuple[str, str], ...] = (
    ("left-hand side", "determinant"),
    ("has to be", "must be"),
    ("removed", "eliminating"),
    ("eliminates", "eliminating"),
    ("sets up", "establishes"),
    ("guarantees", "provides"),
    ("ordered", "ordered"),
    ("reliable", "reliability"),
    ("shortest paths", "shortest path"),
    ("min-priority queue", "priority queue"),
    ("source vertex", "single-source"),
    ("fd", "functional dependency"),
)
_EXPLANATORY_VERB_RE = re.compile(
    r"\b(?:is|are|was|were|uses?|using|requires?|provides?|guarantees?|allows?|ensures?|means|refers?|finds?|explores?|eliminates?|prevents?|causes?|maintains?|must|should|has|have|when|while|whereas|because|so|that|which)\b",
    re.IGNORECASE,
)
_STRONG_NEGATION_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|don't|is\s+not|are\s+not)\b",
    re.IGNORECASE,
)


def _normalize_paraphrase(text: str) -> str:
    """Normalize common academic phrasings so valid paraphrases align with reference prose."""
    out = text.lower()
    for src, dst in _PARAPHRASE_MAP:
        out = out.replace(src, dst)
    return out


def evaluate_viva_answer(
    student_answer: str,
    reference_answer: str,
    topic_name: str,
) -> dict[str, object]:
    """Evaluate a student's viva answer against the grounded reference answer."""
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
    sim_matrix, _ = compute_similarity_matrix([norm_student], [norm_ref])
    vec_sim = float(sim_matrix[0, 0]) if sim_matrix.size else 0.0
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
    if has_explanatory_prose and concept_recall >= 0.45 and vec_sim >= 0.25:
        raw_score = max(raw_score, min(0.88, 0.45 + 0.45 * concept_recall))
    elif has_explanatory_prose and concept_recall >= 0.20 and concept_precision >= 0.35 and vec_sim >= 0.12:
        # Concise, accurate partial answers deserve partial credit without rewarding fluff
        raw_score = max(raw_score, min(0.68, 0.25 + 0.30 * concept_precision + 0.45 * concept_recall))
    elif has_explanatory_prose and concept_recall >= 0.25 and vec_sim >= 0.15:
        raw_score = max(raw_score, 0.45)

    if is_keyword_stuffing:
        raw_score = min(raw_score, 0.35)
    if vec_sim < 0.08 and kw_sim < 0.20:
        raw_score = min(raw_score, 0.20)

    possible_contradiction = (
        bool(_STRONG_NEGATION_RE.search(cleaned)) != bool(_STRONG_NEGATION_RE.search(reference_answer))
        and (kw_sim >= 0.35 or concept_recall >= 0.30)
    )
    if possible_contradiction:
        raw_score = min(raw_score, 0.35)
    score_out_of_10 = round(max(1.0, raw_score * 10.0), 1)

    missing_terms = sorted(tokenize_keywords(reference_answer) - tokenize_keywords(norm_student))[:5]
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
        "missing_concepts": missing_terms,
        "follow_up_question": follow_up_question,
        "feedback": feedback,
    }
