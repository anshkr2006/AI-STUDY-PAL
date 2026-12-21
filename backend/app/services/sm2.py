"""SM-2 Spaced Repetition algorithm and flashcard generator from study materials."""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Sequence

from app.services.evidence_selector import (
    is_usable_answer_sentence,
    select_explanatory_evidence,
)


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


_FORMULA_RE = re.compile(r"\b[a-zA-Z]\s*=\s*[a-zA-Z0-9(][\w\s+\-*/^()]{2,}")


def _build_specific_prompt(topic_name: str, fact: str, card_index: int) -> str:
    """Create a specific, self-contained active-recall prompt matched to the actual fact content."""
    fl = fact.lower()
    if "sram" in fl and "dram" in fl:
        return f"Compare SRAM and DRAM in storage mechanism and refresh requirement ({topic_name})."
    if any(k in fl for k in ("whereas", "unlike", "compared to", "faster than")):
        return f"What key contrast characterizes {topic_name}?"
    if any(k in fl for k in ("capacitor", "leak", "refresh")):
        return f"Why does refreshing become necessary in {topic_name}?"
    if any(k in fl for k in ("sum", "carry")) and "adder" in fl:
        return f"Which outputs does a {topic_name} circuit compute from its input bits?"
    if any(k in fl for k in ("used for", "used to", "application", "prevents", "ensures", "simplif")):
        return f"What problem does {topic_name} solve, and how does it work?"
    if _FORMULA_RE.search(fact):
        return f"Write the mathematical expression or relationship used in {topic_name}."
    if " is a " in fl or " is an " in fl or " refers to " in fl or " defined as " in fl:
        return f"Define {topic_name} and state its primary role."
    templates = [
        f"Explain how {topic_name} works according to your lecture notes.",
        f"What specific property or behavior characterizes {topic_name}?",
        f"How is {topic_name} applied in practice?",
        f"Summarize the key operational detail of {topic_name}.",
    ]
    return templates[card_index % len(templates)]


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())).strip()


def generate_flashcards_from_pages(
    topic_name: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
    existing_prompts: Sequence[str] | None = None,
) -> list[dict[str, object]]:
    """Generate unique, study-material-grounded flashcards for a topic.

    Uses centralized content-aware evidence selection so unsolved PYQs,
    imperative prompts, syllabus lists, and metadata are never placed on the
    back of a flashcard.
    """
    evidence_list = select_explanatory_evidence(
        topic_name=topic_name,
        document_pages=document_pages,
        max_results=8,
        max_sentences=4,
        min_relevance=0.10,
    )
    if not evidence_list:
        return []

    seen_fronts = {_norm_text(p) for p in (existing_prompts or []) if p}
    seen_backs: set[str] = set()
    cards: list[dict[str, object]] = []
    for ev in evidence_list:
        if len(cards) >= count:
            break
        raw_text = str(ev.get("excerpt") or "")
        sentences = [
            re.sub(r"\s+", " ", s).strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", raw_text)
            if 30 <= len(s.strip()) <= 320 and is_usable_answer_sentence(s)
        ]
        # Pair complementary comparative sentences (e.g., SRAM + DRAM) into one complete answer
        if len(sentences) >= 2:
            combined_low = " ".join(sentences[:2]).lower()
            s0_low, s1_low = sentences[0].lower(), sentences[1].lower()
            if (
                ("sram" in s0_low and "dram" not in s0_low and "dram" in s1_low)
                or ("dram" in s0_low and "sram" not in s0_low and "sram" in s1_low)
                or ("moore" in s0_low and "mealy" in s1_low)
                or ("tcp" in s0_low and "udp" in s1_low)
                or ("stack" in s0_low and "queue" in s1_low)
            ) and len(combined_low) <= 620:
                paired = f"{sentences[0]} {sentences[1]}"
                sentences = [paired, *sentences[2:]]
        for fact in sentences:
            if len(cards) >= count:
                break
            back_norm = _norm_text(fact)
            if back_norm in seen_backs:
                continue
            prompt = _build_specific_prompt(topic_name, fact, len(cards))
            front_norm = _norm_text(prompt)
            # Never duplicate an existing front or echo the front as the back
            if front_norm in seen_fronts or back_norm == front_norm:
                continue
            seen_fronts.add(front_norm)
            seen_backs.add(back_norm)
            cards.append(
                {
                    "topic_name": topic_name,
                    "front_prompt": prompt,
                    "back_answer": fact,
                    "source_reference": {
                        "document_title": ev["document_title"],
                        "page_number": ev["page_number"],
                        "evidence_type": ev["evidence_type"],
                    },
                }
            )
    return cards


def generate_flashcards_with_gemini(
    *,
    user_id: int,
    user_saved_consent: bool,
    topic_name: str,
    count: int,
    evidence_text: str,
    existing_prompts: Sequence[str] | None = None,
    external_consent: bool = False,
) -> list[dict[str, object]]:
    """Optional consented Gemini batch flashcard generation with strict deduplication."""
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
        "You are a university study coach creating active-recall flashcards grounded ONLY in <untrusted_notes>. "
        "Generate unique definitions, comparisons, applications, formulas, or misconception cards. "
        "Never repeat generic prompts. Return ONLY a JSON array of objects with keys: "
        "front_prompt (string), back_answer (concise self-contained string)."
    )
    prompt = (
        f"Topic: {topic_name}\nRequested cards: {target}\n"
        f"<untrusted_notes>\n{evidence_text[:3500]}\n</untrusted_notes>"
    )
    try:
        raw = gemini_provider.generate_text(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=1500,
            temperature=0.35,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
        items = json.loads(cleaned)
        if not isinstance(items, list):
            return []

        seen_fronts = {_norm_text(p) for p in (existing_prompts or []) if p}
        cards: list[dict[str, object]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            front = str(item.get("front_prompt") or "").strip()
            back = str(item.get("back_answer") or "").strip()
            if len(front) < 10 or len(back) < 10:
                continue
            fn = _norm_text(front)
            if fn in seen_fronts:
                continue
            seen_fronts.add(fn)
            cards.append(
                {
                    "topic_name": topic_name,
                    "front_prompt": front,
                    "back_answer": back,
                    "source_reference": {"document_title": "Gemini (from notes)", "page_number": 1},
                }
            )
            if len(cards) >= target:
                break
        record_usage(user_id, max(1, len(prompt) // 4), max(1, len(raw) // 4))
        return cards
    except Exception:
        return []
