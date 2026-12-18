"""SM-2 Spaced Repetition algorithm and flashcard generator from study materials."""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Sequence

from app.services.nlp_service import chunk_document_pages, compute_similarity_matrix


def apply_sm2(
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    quality: int,
    review_date: date,
) -> tuple[int, int, float, date]:
    """Compute next SM-2 spaced repetition state for quality in [0..5]."""
    quality = max(0, min(5, int(quality)))
    new_ef = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ef = max(1.3, round(new_ef, 4))

    if quality < 3:
        new_reps = 0
        new_interval = 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(interval_days * new_ef))
        new_reps = repetitions + 1

    next_date = review_date + timedelta(days=new_interval)
    return new_reps, new_interval, new_ef, next_date


def generate_flashcards_from_pages(
    topic_name: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Generate study-material-grounded flashcards for a topic."""
    chunks = chunk_document_pages(document_pages, chunk_size=750, overlap=80)
    if not chunks:
        return []

    sim_matrix, _ = compute_similarity_matrix([topic_name], [c.text for c in chunks])
    ranked = sorted(
        [(float(sim_matrix[0, i]), i) for i in range(len(chunks))],
        key=lambda x: x[0],
        reverse=True,
    )

    cards: list[dict[str, object]] = []
    for _, idx in ranked:
        if len(cards) >= count:
            break
        chunk = chunks[idx]
        sentences = [
            re.sub(r"\s+", " ", s).strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", chunk.text)
            if 30 <= len(s.strip()) <= 300
        ]
        if not sentences:
            continue
        fact = sentences[0]
        cards.append(
            {
                "topic_name": topic_name,
                "front_prompt": f"Recall key concept for '{topic_name}' (from {chunk.document_title}, p. {chunk.page_number}): What is the core rule or definition?",
                "back_answer": fact,
                "source_reference": {
                    "document_title": chunk.document_title,
                    "page_number": chunk.page_number,
                },
            }
        )
    return cards
