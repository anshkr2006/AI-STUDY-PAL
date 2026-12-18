"""Source-grounded MCQ generation and validation service."""

from __future__ import annotations

import random
import re
from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    tokenize_keywords,
)
from app.services.syllabus_analyzer import is_assignment_or_question_chunk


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


_HEADER_NOISE_RE = re.compile(
    r"(?:unit\s*\d+|section\s*[a-z]|tutorial\s*sheet|assignment|faculty|school\s*of|review\s*date|subject\s*code|subject\s*name|name\s*of\s*faculty|hncu-frm|department\s*:|semester\s*:|class\s*:|course\s*:|date\s*:|\b(?:dr|prof)\.\s*[a-z])",
    re.IGNORECASE,
)
_IMPERATIVE_PROMPT_RE = re.compile(
    r"^(?:explain|differentiate|compare|contrast|define|describe|discuss|write|draw|list|state|design|simplify|convert|derive|show|prove|find|calculate|solve|determine|what|why|how|which)\b",
    re.IGNORECASE,
)
_GENERIC_CLOZE_WORDS = frozenset(
    {
        "following", "between", "compare", "contrast", "explain", "define",
        "differentiate", "describe", "discuss", "write", "short", "notes",
        "basis", "using", "given", "below", "above", "various", "different",
    }
)


def _is_metadata_line(line: str) -> bool:
    """Detect form headers, key-value metadata, or short title lines."""
    if _HEADER_NOISE_RE.search(line):
        return True
    if line.count(":") >= 2:
        return True
    return False


def _extract_candidate_sentences(text: str) -> list[str]:
    """Split text into clean, complete explanatory sentences (skipping headers & prompts)."""
    kept_lines = [
        ln.strip()
        for ln in text.splitlines()
        if ln.strip() and not _is_metadata_line(ln.strip())
    ]
    if not kept_lines:
        return []
    normalized = re.sub(r"-\s*\n\s*", "-", "\n".join(kept_lines))
    normalized = re.sub(r"\s+", " ", normalized).strip()
    raw_sentences = re.split(r"(?<=[.!?])\s+|\bQ\d+\.\s*", normalized)
    results: list[str] = []
    for raw in raw_sentences:
        s = re.sub(r"^\s*\d+[.)]\s*", "", raw).strip()
        if not (40 <= len(s) <= 260):
            continue
        if s.endswith("?") or _is_metadata_line(s) or _IMPERATIVE_PROMPT_RE.match(s):
            continue
        if re.search(r"\b(?:the|a|an|of|on|in|to|for|with|by|and|or)\s*$", s, re.IGNORECASE):
            continue
        results.append(s)
    return results


def generate_grounded_mcqs(
    topic_name: str,
    difficulty: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Generate source-grounded MCQs from uploaded study materials."""
    chunks = chunk_document_pages(document_pages, chunk_size=900, overlap=100)
    if not chunks:
        return []

    sim_matrix, _ = compute_similarity_matrix([topic_name], [c.text for c in chunks])
    ranked = sorted(
        [(float(sim_matrix[0, idx]), idx) for idx in range(len(chunks))],
        key=lambda x: x[0],
        reverse=True,
    )

    # Gather a pool of domain terms from the subject's materials for distractors
    corpus_terms: list[str] = []
    for _, idx in ranked[:8]:
        for kw in tokenize_keywords(chunks[idx].text):
            if len(kw) >= 4 and kw not in corpus_terms:
                corpus_terms.append(kw)

    generated: list[dict[str, object]] = []
    used_questions: set[str] = set()
    rng = random.Random(42)

    for score, idx in ranked:
        if len(generated) >= count:
            break
        if score < 0.05 and len(generated) > 0:
            break
        chunk = chunks[idx]
        if is_assignment_or_question_chunk(chunk.document_title, chunk.text):
            continue
        sentences = _extract_candidate_sentences(chunk.text)
        for sent in sentences:
            if len(generated) >= count:
                break

            # Pick a meaningful keyword in the sentence to form a grounded cloze/concept question
            words = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{3,}\b", sent)
            topic_words = tokenize_keywords(topic_name)
            candidates = [
                w
                for w in words
                if w.lower() not in topic_words
                and w.lower() not in _GENERIC_CLOZE_WORDS
                and len(w) >= 5
            ]
            if not candidates:
                candidates = [
                    w for w in words if w.lower() not in _GENERIC_CLOZE_WORDS and len(w) >= 4
                ]
            if not candidates:
                continue

            target = candidates[0] if difficulty == "easy" else candidates[-1]
            blanked = re.sub(rf"\b{re.escape(target)}\b", "______", sent, count=1)
            if blanked == sent or blanked in used_questions:
                continue

            distractor_pool = [
                t
                for t in corpus_terms
                if t.lower() != target.lower() and t.lower() not in sent.lower()
            ]
            if len(distractor_pool) < 3:
                fallback_pool = [
                    "Normalization",
                    "Encapsulation",
                    "Concurrency",
                    "Polymorphism",
                    "Indexing",
                    "Abstraction",
                ]
                for fb in fallback_pool:
                    if fb.lower() != target.lower() and fb not in distractor_pool:
                        distractor_pool.append(fb)

            distractors = [d.capitalize() if target[0].isupper() else d for d in distractor_pool[:3]]
            options = [target, *distractors]
            rng.shuffle(options)
            correct_idx = options.index(target)

            q_obj = {
                "topic_name": topic_name,
                "difficulty": difficulty,
                "question_text": (
                    f"[{difficulty.capitalize()} · {topic_name}] Complete the statement from your study notes: \"{blanked}\""
                ),
                "options": options,
                "correct_index": correct_idx,
                "explanation": (
                    f"According to {chunk.document_title} (page {chunk.page_number}): \"{sent}\""
                ),
                "source_reference": {
                    "document_title": chunk.document_title,
                    "page_number": chunk.page_number,
                },
                "is_ai_generated": True,
            }

            if not validate_mcq_payload(q_obj):
                used_questions.add(blanked)
                generated.append(q_obj)

    return generated
