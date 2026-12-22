"""Source-grounded MCQ generation and validation service."""

from __future__ import annotations

import random
import re
from typing import Sequence

from app.services.evidence_selector import (
    filter_topic_sentences,
    select_explanatory_evidence,
)
from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    keyword_overlap_score,
    tokenize_keywords,
)
from app.services.syllabus_analyzer import (
    is_assignment_or_question_chunk,
    is_outline_or_mention_only_chunk,
)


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


def generate_mcqs_with_gemini(
    *,
    user_id: int,
    user_saved_consent: bool,
    topic_name: str,
    evidence_text: str,
    difficulty: str = "medium",
    count: int = 5,
    external_consent: bool = False,
) -> list[dict[str, object]]:
    """Optional consented batch MCQ generation via Gemini with strict server-side validation."""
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
        "You are a university exam question writer. Generate conceptual, application, comparison, "
        "or reasoning MCQs grounded ONLY in <untrusted_notes>. Never use metadata, course codes, "
        "or generic word blanks. Return ONLY a JSON array of objects with keys: "
        "question_text, options (4 distinct strings), correct_index (0-3), explanation, difficulty."
    )
    prompt = (
        f"Topic: {topic_name}\nDifficulty: {difficulty}\nRequested count: {target}\n"
        f"<untrusted_notes>\n{evidence_text[:3500]}\n</untrusted_notes>"
    )
    try:
        raw = gemini_provider.generate_text(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=1800,
            temperature=0.3,
        )
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
        items = json.loads(cleaned)
        if not isinstance(items, list):
            return []
        validated: list[dict[str, object]] = []
        seen_q: set[str] = set()
        for item in items:
            if not isinstance(item, dict):
                continue
            if validate_mcq_payload(item):
                continue
            opts = [str(o).strip() for o in item["options"]]  # type: ignore[index]
            if any(is_junk_distractor(o) for o in opts):
                continue
            q_norm = " ".join(str(item["question_text"]).lower().split())
            if q_norm in seen_q:
                continue
            seen_q.add(q_norm)
            validated.append(
                {
                    "question_text": str(item["question_text"]).strip(),
                    "options": opts,
                    "correct_index": int(item["correct_index"]),  # type: ignore[arg-type]
                    "explanation": str(item.get("explanation") or "").strip(),
                    "difficulty": str(item.get("difficulty") or difficulty),
                    "ai_generated": True,
                }
            )
        record_usage(user_id, max(1, len(prompt) // 4), max(1, len(raw) // 4))
        return validated[:target]
    except Exception:
        return []


_HEADER_NOISE_RE = re.compile(
    r"(?:unit\s*\d+|section\s*[a-z]|tutorial\s*sheet|assignment|faculty|school\s*of|review\s*date|subject\s*code|subject\s*name|name\s*of\s*faculty|hncu-frm|department\s*:|semester\s*:|class\s*:|course\s*:|date\s*:|\b(?:dr|prof)\.\s*[a-z]|synthetic\s+(?:test|practice)\s+material|ai\s+study\s+pal|\bpage\s+\d+\b|^[A-Z]{2,5}\d{2,4}\s*/)",
    re.IGNORECASE,
)
_IMPERATIVE_PROMPT_RE = re.compile(
    r"^(?:explain|differentiate|compare|contrast|define|describe|discuss|write|draw|list|state|design|simplify|convert|derive|show|prove|find|calculate|solve|determine|what|why|how|which)\b",
    re.IGNORECASE,
)
_COURSE_CODE_RE = re.compile(r"^[a-z]{2,5}\d{2,4}[a-z]?$", re.IGNORECASE)
_GENERIC_CLOZE_WORDS = frozenset(
    {
        # Prepositions & directional/relational words
        "against", "through", "between", "before", "after", "during", "across",
        "among", "amongst", "around", "behind", "beyond", "inside", "outside",
        "toward", "towards", "throughout", "alongside", "versus", "under",
        "over", "into", "onto", "upon", "from", "with", "about", "without",
        "within", "along", "near", "beside", "until", "since",
        # Conjunctions, determiners, pronouns & quantifiers
        "following", "each", "every", "both", "either", "neither", "another",
        "other", "several", "certain", "various", "different", "many", "most",
        "some", "such", "more", "less", "only", "that", "this", "these", "those",
        "their", "whose", "whom", "while", "where", "which", "when", "then",
        "than", "whether", "although", "though", "unless", "because", "however",
        "therefore", "moreover", "furthermore", "whereas", "unlike", "instead",
        # Generic adverbs & discourse modifiers
        "separately", "frequently", "respectively", "exactly", "remaining",
        "commonly", "typically", "generally", "usually", "often", "sometimes",
        "always", "never", "already", "almost", "directly", "indirectly",
        "solely", "actually", "additional", "actual", "initial", "final",
        "significant", "important", "essential", "basic", "simple", "complex",
        "suitable", "possible", "available", "necessary", "main", "major",
        "large", "small", "high", "low", "fast", "slow", "good", "better", "best",
        "single", "three", "greater", "first", "second", "very", "also",
        # Generic verbs & prompt words
        "compare", "contrast", "explain", "define", "differentiate", "describe",
        "discuss", "write", "short", "notes", "basis", "using", "given", "below",
        "above", "group", "result", "results", "power", "powers", "called",
        "makes", "needs", "holds", "shows", "gives", "takes", "helps", "cause",
        "causes", "value", "values", "form", "number", "numbers", "requires",
        "required", "provides", "provide", "used", "uses", "make", "allows",
        "allow", "made", "does", "have", "been", "were", "will", "would", "could",
        "should", "must", "making", "time", "times", "depends", "consists",
        "contains", "reduces", "reduce", "increases", "increase", "produces",
        "produce", "creates", "create", "forms", "means", "occurs", "measures",
        "achieves", "eliminates", "establishes", "implements", "retains",
        "incurs", "scans", "halves", "generate", "generates", "remains",
        "becomes", "serves", "enables", "ensures", "prevents", "offers",
        "defines", "describes", "explains", "applies", "determines",
        "represents", "supports", "controls", "handles", "performs", "operates",
        "follows", "followed", "replaces", "assigns", "converts", "selects",
        "maintains", "needed", "process", "processes",
    }
)


_DISPLAY_WORD_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9\-]{2,}\b")


def _extract_display_terms(text: str) -> list[str]:
    """Extract ORIGINAL spelling tokens from source text (never truncated stems)."""
    seen: set[str] = set()
    out: list[str] = []
    for tok in _DISPLAY_WORD_RE.findall(text or ""):
        clean = tok.strip("-")
        if len(clean) < 4 and not (clean.isupper() and len(clean) >= 2):
            continue
        key = clean.lower()
        if key in seen or key in _GENERIC_CLOZE_WORDS or clean.isdigit() or is_junk_distractor(clean):
            continue
        seen.add(key)
        out.append(clean)
    return out


def _grammatical_class(word: str) -> str:
    """Lightweight morphological role classifier to ensure compatible MCQ options."""
    w = (word or "").strip()
    if w.isupper() and len(w) >= 2:
        return "acronym"
    wl = w.lower()
    if wl.endswith("ing") and len(wl) > 5:
        return "gerund"
    if wl.endswith("ly") and len(wl) > 4:
        return "adverb"
    if wl.endswith(("ive", "al", "ic", "ous", "able", "ible", "ent", "ant", "ary", "ory")) and len(wl) > 5:
        return "adjective"
    if wl.endswith("er") and wl in {"faster", "slower", "higher", "lower", "larger", "smaller", "denser", "cheaper", "greater", "shorter", "longer", "better", "worse"}:
        return "comparative"
    if wl.endswith("s") and not wl.endswith(("ss", "us", "is")) and len(wl) > 4:
        return "plural_noun"
    return "noun"


def is_junk_distractor(term: str) -> bool:
    """Reject course codes (e.g., ecl255), pure numbers, fragments, and generic words as distractors."""
    t = (term or "").strip()
    if len(t) < 4 and not (t.isupper() and len(t) >= 2):
        return True
    if _COURSE_CODE_RE.match(t) or t.lower() in _GENERIC_CLOZE_WORDS:
        return True
    if not re.match(r"^[A-Za-z][A-Za-z0-9\-]*$", t):
        return True
    return False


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


_CAUSE_EFFECT_RE = re.compile(
    r"\b(?:because|therefore|causes?|causing|prevents?|ensures?|eliminates?|reduces?|allows?)\b",
    re.IGNORECASE,
)
_COMPARISON_RE = re.compile(
    r"\b(?:whereas|unlike|while|compared\s+to|instead\s+of|stronger\s+than|faster\s+than)\b",
    re.IGNORECASE,
)
_APPLICATION_RE = re.compile(
    r"\b(?:used\s+(?:for|to|as)|implemented\s+with|selects?|caches?|routes?|restores?|maps?|computes?|arranges?)\b",
    re.IGNORECASE,
)


def _classify_sentence_type(sent: str, difficulty: str) -> str:
    """Classify a source sentence into conceptual, application, comparison, or cause_effect."""
    if _COMPARISON_RE.search(sent):
        return "comparison"
    if _CAUSE_EFFECT_RE.search(sent):
        return "cause_effect"
    if _APPLICATION_RE.search(sent):
        return "application"
    return "conceptual"


def _build_question_stem(sent: str, blanked: str, q_type: str, topic_name: str, difficulty: str) -> str:
    """Format an honest, difficulty-aware question stem for the classified cloze question type.

    Verbatim fill-in-the-blank questions are labeled honestly as technical cloze rather
    than claiming full scenario-based application reasoning.
    """
    prefix = f"[{difficulty.capitalize()} · {topic_name}]"
    if q_type == "comparison":
        return f"{prefix} Technical cloze (comparison) — complete the contrast from your notes: \"{blanked}\""
    if q_type == "cause_effect":
        return f"{prefix} Technical cloze (cause & effect) — complete the mechanism from your notes: \"{blanked}\""
    if q_type == "application":
        return f"{prefix} Technical cloze (context) — identify the term that completes this statement: \"{blanked}\""
    return f"{prefix} Technical cloze (definition) — identify the term that completes this definition: \"{blanked}\""


def generate_grounded_mcqs(
    topic_name: str,
    difficulty: str,
    count: int,
    document_pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Generate source-grounded MCQs strictly from topic-relevant explanatory evidence.

    Excludes syllabus outlines, administrative metadata, and unsolved PYQ prompts.
    Returns fewer valid questions (or []) when uploaded evidence is insufficient.
    """
    evidence_list = select_explanatory_evidence(
        topic_name=topic_name,
        document_pages=document_pages,
        max_results=8,
        max_sentences=6,
        min_relevance=0.14,
    )
    if not evidence_list:
        return []

    # Build compatible domain distractor pool using ORIGINAL display spelling
    # (never truncated stems from tokenize_keywords(), never syllabus/metadata!)
    corpus_terms: list[str] = []
    seen_lower: set[str] = set()
    for ev in evidence_list:
        for tok in _extract_display_terms(str(ev.get("excerpt") or "")):
            if tok.lower() not in seen_lower:
                seen_lower.add(tok.lower())
                corpus_terms.append(tok)

    # Secondary subject-level distractor pool from other explanatory pages ONLY if needed
    # (never syllabus outlines, PYQ prompts, or metadata!)
    if len(corpus_terms) < 18:
        raw_chunks = chunk_document_pages(document_pages, chunk_size=900, overlap=100)
        for ch in raw_chunks[:6]:
            if is_assignment_or_question_chunk(ch.document_title, ch.text) or is_outline_or_mention_only_chunk(ch.text):
                continue
            for tok in _extract_display_terms(ch.text):
                if tok.lower() not in seen_lower:
                    seen_lower.add(tok.lower())
                    corpus_terms.append(tok)

    generated: list[dict[str, object]] = []
    used_questions: set[str] = set()
    used_targets: set[str] = set()
    rng = random.Random(42)
    diff_norm = difficulty.lower().strip() if difficulty else "medium"
    preferred_order = {
        "easy": ("conceptual", "application", "comparison", "cause_effect"),
        "medium": ("application", "comparison", "conceptual", "cause_effect"),
        "hard": ("cause_effect", "comparison", "application", "conceptual"),
    }.get(diff_norm, ("conceptual", "application", "comparison", "cause_effect"))

    for ev in evidence_list:
        if len(generated) >= count:
            break
        ev_text = str(ev.get("excerpt") or "")
        doc_title = str(ev.get("document_title") or "Notes")
        page_num = int(ev.get("page_number") or 1)
        is_section_matched = bool(ev.get("section_matched"))
        sentences = filter_topic_sentences(ev_text, topic_name, max_sentences=6)
        if not sentences:
            sentences = _extract_candidate_sentences(ev_text)
        if not sentences:
            continue
        # Sort sentences to prioritize the question type matching requested difficulty
        sentences_sorted = sorted(
            sentences,
            key=lambda s: preferred_order.index(_classify_sentence_type(s, diff_norm)),
        )
        for sent in sentences_sorted:
            if len(generated) >= count:
                break
            # Enforce direct topic relevance on non-section-inherited sentences (blocks off-topic leaks!)
            if not is_section_matched and keyword_overlap_score(topic_name, sent) < 0.08:
                continue

            q_type = _classify_sentence_type(sent, diff_norm)
            words = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{3,}\b", sent)
            topic_words = tokenize_keywords(topic_name)
            candidates = [
                w
                for w in words
                if w.lower() not in topic_words
                and w.lower() not in _GENERIC_CLOZE_WORDS
                and w.lower() not in used_targets
                and not is_junk_distractor(w)
                and len(w) >= 5
            ]
            if not candidates:
                candidates = [
                    w
                    for w in words
                    if w.lower() not in _GENERIC_CLOZE_WORDS
                    and w.lower() not in used_targets
                    and not is_junk_distractor(w)
                    and len(w) >= 4
                ]
            if not candidates:
                continue

            # Try candidate targets in priority order until one has >= 3 compatible distractors
            candidates.sort(key=lambda w: (not w.isupper(), -len(w)))
            selected_target = None
            selected_blanked = None
            selected_distractors: list[str] = []
            for cand in candidates:
                blk = re.sub(rf"\b{re.escape(cand)}\b", "______", sent, count=1)
                if blk == sent or blk in used_questions:
                    continue
                cand_class = _grammatical_class(cand)
                local_terms = {t.lower() for t in _extract_display_terms(ev_text)}
                topic_header_terms = set(tokenize_keywords(topic_name))
                pool = [
                    t
                    for t in corpus_terms
                    if t.lower() != cand.lower()
                    and t.lower() not in sent.lower()
                    and t.lower() not in _GENERIC_CLOZE_WORDS
                    and cand.lower() not in t.lower()
                    and t.lower() not in cand.lower()
                    and not t.isdigit()
                    and not is_junk_distractor(t)
                    and _grammatical_class(t) == cand_class
                ]
                # Prefer distractors from the SAME explanatory excerpt, not bare topic header words,
                # and with comparable word length for more plausible academic options.
                pool.sort(
                    key=lambda t: (
                        t.lower() not in local_terms,
                        t.lower() in topic_header_terms,
                        abs(len(t) - len(cand)),
                    )
                )
                if len(pool) >= 3:
                    selected_target = cand
                    selected_blanked = blk
                    selected_distractors = [
                        d.capitalize() if cand[0].isupper() and not cand.isupper() else d
                        for d in pool[:3]
                    ]
                    break

            if not selected_target or not selected_blanked:
                continue

            target = selected_target
            blanked = selected_blanked
            distractors = selected_distractors
            options = [target, *distractors]
            rng.shuffle(options)
            correct_idx = options.index(target)

            q_obj = {
                "topic_name": topic_name,
                "difficulty": diff_norm,
                "question_type": q_type,
                "question_text": _build_question_stem(sent, blanked, q_type, topic_name, diff_norm),
                "options": options,
                "correct_index": correct_idx,
                "explanation": (
                    f"[{q_type.replace('_', ' ').title()}] According to {doc_title} "
                    f"(page {page_num}): \"{sent}\""
                ),
                "source_reference": {
                    "document_title": doc_title,
                    "page_number": page_num,
                },
                "is_ai_generated": True,
            }

            if not validate_mcq_payload(q_obj):
                used_questions.add(blanked)
                used_targets.add(target.lower())
                generated.append(q_obj)

    return generated
