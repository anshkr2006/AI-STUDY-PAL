"""Source-grounded Viva question generation and rubric-based answer evaluation."""

from __future__ import annotations

from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    keyword_overlap_score,
    tokenize_keywords,
)


def generate_viva_question(
    topic_name: str,
    difficulty: str,
    turn_number: int,
    document_pages: Sequence[dict[str, object]],
    is_prerequisite_check: bool = False,
) -> dict[str, object]:
    """Generate a single grounded viva question and reference answer."""
    chunks = chunk_document_pages(document_pages, chunk_size=750, overlap=100)
    reference_answer = f"Key concepts of {topic_name}: definition, mechanism, and practical example."
    source_ref = None

    if chunks:
        sim_matrix, _ = compute_similarity_matrix([topic_name], [c.text for c in chunks])
        ranked = sorted(
            [(float(sim_matrix[0, i]), i) for i in range(len(chunks))],
            key=lambda x: x[0],
            reverse=True,
        )
        pick_idx = ranked[min(turn_number - 1, len(ranked) - 1)][1]
        chosen = chunks[pick_idx]
        reference_answer = chosen.text[:500].strip()
        source_ref = {
            "document_title": chosen.document_title,
            "page_number": chosen.page_number,
        }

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

    # Length & completeness factor
    word_count = len(cleaned.split())
    depth_bonus = min(0.20, word_count / 120.0)

    raw_score = min(1.0, 0.45 * vec_sim + 0.35 * kw_sim + 0.15 * topic_kw + depth_bonus)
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
            f"Estimated score ({score_out_of_10}/10 · Strong): Clear and well-grounded explanation.{missing_hint}"
        )
    elif score_out_of_10 >= 5.0:
        clarity = "Developing"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Developing): Good start, but your explanation can be more precise.{missing_hint}"
        )
    else:
        clarity = "Needs Review"
        feedback = (
            f"Estimated score ({score_out_of_10}/10 · Needs Review): Key concepts were missed.{missing_hint}"
        )

    return {
        "score": score_out_of_10,
        "clarity_label": clarity,
        "feedback": feedback,
    }
