"""Source-grounded Viva question generation and rubric-based answer evaluation."""

from __future__ import annotations

import re
from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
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
            "feedback": (
                f"Estimated score (1.0/10): Your answer was too brief. "
                f"Include clear definitions and key terms for '{topic_name}'."
            ),
        }

    sim_matrix, _ = compute_similarity_matrix([cleaned], [reference_answer])
    vec_sim = float(sim_matrix[0, 0]) if sim_matrix.size else 0.0
    kw_sim = keyword_overlap_score(reference_answer, cleaned)
    topic_kw = keyword_overlap_score(topic_name, cleaned)

    # Similarity is an estimate of evidence alignment, not a factual correctness test.
    words = re.findall(r"[a-z0-9]+", cleaned.lower())
    unique_ratio = len(set(words)) / max(1, len(words))
    raw_score = min(1.0, 0.50 * vec_sim + 0.40 * kw_sim + 0.10 * topic_kw)
    if unique_ratio < 0.45:
        raw_score = min(raw_score, 0.4)
    if vec_sim < 0.10 and kw_sim < 0.25:
        raw_score = min(raw_score, 0.2)
    negation = re.compile(r"\b(?:not|never|cannot|no|without)\b", re.I)
    possible_contradiction = (
        bool(negation.search(cleaned)) != bool(negation.search(reference_answer))
        and kw_sim >= 0.4
    )
    if possible_contradiction:
        raw_score = min(raw_score, 0.4)
    score_out_of_10 = round(max(1.0, raw_score * 10.0), 1)

    missing_terms = sorted(tokenize_keywords(reference_answer) - tokenize_keywords(cleaned))[:5]
    missing_hint = (
        f" Consider mentioning: {', '.join(missing_terms)}."
        if missing_terms
        else ""
    )

    if score_out_of_10 >= 7.5:
        clarity = "Strong"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Strong): High textual alignment with the reference.{missing_hint}"
        )
    elif score_out_of_10 >= 5.0:
        clarity = "Developing"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Developing): Good start, but your explanation can be more precise.{missing_hint}"
        )
    else:
        clarity = "Needs Review"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Needs Review): Low textual alignment with the reference.{missing_hint}"
        )

    if possible_contradiction:
        feedback += " Possible contradiction detected; check the source passage."
    feedback += " This is a heuristic evidence-alignment estimate; factual accuracy requires review."
    return {
        "score": score_out_of_10,
        "clarity_label": clarity,
        "feedback": feedback,
    }
