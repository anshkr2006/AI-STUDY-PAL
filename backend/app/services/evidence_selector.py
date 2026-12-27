"""Centralized, content-aware academic evidence classification & retrieval.

Classifies passages using actual text structure (not filenames alone), rejects
unsolved exam prompts / assignment instructions / syllabus outlines / metadata
as answer evidence, and extracts answer bodies from genuinely solved questions.
"""

from __future__ import annotations

import re
from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    keyword_overlap_score,
    tokenize_keywords,
)
from app.services.topic_matcher import score_topic_similarity

# Evidence types that are valid as explanatory/answer grounding
VALID_ANSWER_TYPES = frozenset({"explanatory_notes", "worked_example", "solved_question"})

_QUESTION_PREFIX_RE = re.compile(
    r"^\s*(?:Q\.?\s*\d+[a-z]?[\.\):]|\d+[\.\)]\s*(?:\([a-z]\)\s*)?|\([a-z0-9]{1,3}\)\s*)",
    re.IGNORECASE,
)

_MARKS_OR_EXAM_RE = re.compile(
    r"(?:\(\s*\d+\s*(?:marks?|pts?|points?)\s*\)|\b\d+\s*marks?\b|\bexam\s+year\s*[:\-]?\s*\d{4}\b|\battempt\s+any\b|\bmaximum\s+marks\b|\btime\s*:\s*\d+\s*h(?:rs?|ours?)?\b)",
    re.IGNORECASE,
)

_IMPERATIVE_PROMPT_RE = re.compile(
    r"^\s*(?:(?:Q\.?\s*\d+[a-z]?[\.\):]|\d+[\.\)]|\([a-z]\))\s*)?"
    r"(?:explain|compare|contrast|differentiate|distinguish|describe|discuss|define|"
    r"derive|prove|state\s+and\s+prove|write\s+(?:a\s+)?(?:short\s+)?note|list|enumerate|"
    r"convert|calculate|compute|find|determine|simplify|design|draw|sketch|construct|"
    r"implement|evaluate|show\s+that|justify|illustrate|mention|outline|give\s+reasons)\b",
    re.IGNORECASE,
)

_SOLUTION_MARKER_RE = re.compile(
    r"(?:^|\n|\s)(?:answer|ans|solution|sol|explanation)\s*[:\-]\s*",
    re.IGNORECASE,
)

_SYLLABUS_HEADER_RE = re.compile(
    r"(?:\b(?:unit|module|chapter)\s*[\-\s]*(?:\d+|[ivx]+)\s*[:\-]|\bcourse\s+outcomes?\b|\bsyllabus\b|\bcredits?\s*[:\-]|\blectures?\s*[:\-]?\s*\d+\b|\bprerequisites?\s*[:\-])",
    re.IGNORECASE,
)

_METADATA_LINE_RE = re.compile(
    r"(?:^\s*[A-Z]{2,6}[\-\s]?\d{2,4}\b|^\s*page\s+\d+(?:\s+of\s+\d+)?\s*$|synthetic\s+(?:test|practice)\s+material|ai\s+study\s+pal|^\s*total\s+pages\s*[:\-]|^\s*course\s+code\s*[:\-]|^\s*max(?:imum)?\s+marks\s*[:\-])",
    re.IGNORECASE,
)

_WORKED_EXAMPLE_RE = re.compile(
    r"(?:\bworked\s+example\b|\bexample\s*\d*\s*[:\-]|\bstep\s+\d+\s*[:\-]|\btherefore\b|\bhence\b|\bgiven\s*[:\-])",
    re.IGNORECASE,
)

_PROSE_CUE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being|has|have|had|can|could|may|might|must|will|would|"
    r"because|therefore|however|whereas|while|unlike|when|where|which|that|so|thus|hence|"
    r"before|after|during|through|between|without|only|each|every|both|into|from|using|"
    r"depends?|removes?|eliminates?|establishes?|guarantees?|synchroniz\w*|provides?|allows?|"
    r"prevents?|reduces?|requires?|stores?|uses?|works?|operates?|ensures?|refers?|means?|"
    r"causes?|maintains?|allocates?|schedules?|transfers?|maps?|routes?|handles?|performs?|"
    r"locates?|divides?|searches?|finds?|sorts?|traverses?|compares?|computes?|returns?|"
    r"evaluates?|executes?|halves?|repeats?|repeatedly|coordinates?|checks?|splits?|merges?|"
    r"inserts?|deletes?|visits?|selects?|replaces?|assigns?|measures?|converts?|produces?|"
    r"generates?|applies?|determines?|represents?|consists?|contains?|supports?|extends?|"
    r"enforces?|controls?|limits?|tracks?|detects?|resolves?|continues?|changes?|groups?|"
    r"adds?|retains?|leaks?|offers?|translates?|follows?|minimizes?|organizes?|speeds?|"
    r"manages?|maximizes?|balances?|transmits?|connects?|measures?|equals?|"
    r"providing|leaving|mapping|computing|solving|yielding|giving|showing|requiring)\b",
    re.IGNORECASE,
)


_MATH_EXPRESSION_RE = re.compile(
    r"(?:[A-Za-z0-9_\)\]]\s*=\s*[A-Za-z0-9_\(\[\+\-\*/\^]|"
    r"\b(?:det|lim|sum|int|log|ln|sqrt|O|Theta|Omega)\s*\(|"
    r"->|=>|<=|>=|±|∑|∫|√|λ|α|β|θ)",
)
_TABLE_ROW_RE = re.compile(r"^[^|\n]+\|[^|\n]+\|[^|\n]+$")


def _is_math_or_technical_expression(text: str) -> bool:
    """Return True for valid equations, formulas, matrix/recurrence expressions, or table rows."""
    s = (text or "").strip()
    if len(s) < 16:
        return False
    # Reject bare numbers or isolated variable assignments like "x = 5" without context
    if re.match(r"^[A-Za-z0-9_]+\s*=\s*[\d.\-]+$", s):
        return False
    if _TABLE_ROW_RE.match(s):
        return True
    if _MATH_EXPRESSION_RE.search(s) and len(s.split()) >= 3:
        return True
    return False


def _has_explanatory_prose(text: str) -> bool:
    """Return True if text reads like declarative academic prose rather than a bare topic label."""
    words = text.split()
    if len(words) < 6:
        return False
    # Reject title-case / ALL-CAPS headings that lack sentence prose
    lowercase_words = sum(1 for w in words if w[:1].islower())
    if lowercase_words < 2:
        return False
    return bool(_PROSE_CUE_RE.search(text))


def extract_solution_body(text: str) -> str | None:
    """If text contains an explicit Answer/Solution marker followed by prose, return the body."""
    match = _SOLUTION_MARKER_RE.search(text or "")
    if not match:
        return None
    body = text[match.end():].strip()
    if len(body) < 25:
        return None
    # Reject if the solution body is itself just another question
    if body.endswith("?") and len(body) < 120:
        return None
    return re.sub(r"\s+", " ", body).strip()


def is_usable_answer_sentence(sentence: str) -> bool:
    """Return True only if a single sentence is complete, declarative, and answer-worthy."""
    s = re.sub(r"\s+", " ", (sentence or "")).strip()
    is_math_tech = _is_math_or_technical_expression(s)
    if len(s) < (15 if is_math_tech else 24):
        return False
    if s.endswith("?"):
        return False
    # Reject demonstrably broken/clipped prose fragments lacking terminal punctuation.
    # Pure math/table lines (e.g. "det(A - lambda * I) = 0", "A | B | C") are exempt,
    # whereas long English prose sentences that merely mention a symbol inline (e.g. "X -> Y")
    # must still end with sentence punctuation.
    words = s.split()
    lowercase_words = sum(1 for w in words if w[:1].islower())
    is_prose_length = len(words) >= 8 and lowercase_words >= 4 and not _TABLE_ROW_RE.match(s)
    if (not is_math_tech or is_prose_length) and not re.search(r"[.!][\"'\)\]]*\s*$", s):
        return False
    if _METADATA_LINE_RE.search(s):
        return False
    if _MARKS_OR_EXAM_RE.search(s):
        return False
    if _IMPERATIVE_PROMPT_RE.match(s):
        return False
    if _QUESTION_PREFIX_RE.match(s) and not _has_explanatory_prose(s):
        return False
    # Reject pure syllabus unit headings or short colon-terminated labels
    if _SYLLABUS_HEADER_RE.search(s) and len(s.split()) <= 10:
        return False
    if s.endswith(":") and len(s.split()) <= 8:
        return False
    # Reject numbered topic list fragments with no declarative prose or math/technical expression
    if not (_has_explanatory_prose(s) or _is_math_or_technical_expression(s)):
        return False
    return True


def strip_question_and_metadata_lines(text: str) -> list[str]:
    """Filter out administrative headers, marks, syllabus labels, and standalone prompts."""
    kept: list[str] = []
    for raw_line in (text or "").splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        # Preserve inline Answer:/Solution: body if present
        sol = extract_solution_body(line)
        if sol:
            kept.append(sol)
            continue
        if _METADATA_LINE_RE.search(line):
            continue
        if _MARKS_OR_EXAM_RE.search(line):
            continue
        if _SYLLABUS_HEADER_RE.search(line) and len(line.split()) <= 12:
            continue
        if line.endswith("?"):
            continue
        if _IMPERATIVE_PROMPT_RE.match(line):
            continue
        if _QUESTION_PREFIX_RE.match(line) and not _has_explanatory_prose(line):
            continue
        # Skip heading-only lines ending with ':'
        if line.endswith(":") and len(line.split()) <= 9:
            continue
        kept.append(line)
    return kept


def classify_passage(
    text: str,
    category: str | None = None,
    document_title: str = "",
) -> dict[str, object]:
    """Classify a passage based on actual content structure (category is a soft prior only).

    Returns {"evidence_type": str, "clean_text": str, "is_answer_eligible": bool}.
    """
    raw = (text or "").strip()
    if len(raw) < 25:
        return {"evidence_type": "metadata", "clean_text": "", "is_answer_eligible": False}

    # 1. Explicit solved question (even inside a PYQ document!)
    sol_body = extract_solution_body(raw)
    if sol_body and is_usable_answer_sentence(sol_body.split(". ")[0] + "."):
        return {
            "evidence_type": "solved_question",
            "clean_text": sol_body,
            "is_answer_eligible": True,
        }

    cat = (category or "").strip().lower()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    declarative_lines = strip_question_and_metadata_lines(raw)
    # Check sentence-level usability per line (prevents clipped lines without terminal
    # punctuation from being glued onto the next complete sentence).
    usable_sents: list[str] = []
    for dl in declarative_lines:
        for s in re.split(r"(?<=[.!?])\s+", dl):
            s = s.strip()
            if is_usable_answer_sentence(s):
                usable_sents.append(s)

    # Strong exam/question signals even if filename is misleading!
    q_marker_count = sum(
        1
        for ln in lines
        if _QUESTION_PREFIX_RE.match(ln)
        or _MARKS_OR_EXAM_RE.search(ln)
        or _IMPERATIVE_PROMPT_RE.match(ln)
        or ln.endswith("?")
    )
    syl_header_count = sum(1 for ln in lines if _SYLLABUS_HEADER_RE.search(ln))

    # If the chunk is explicitly labeled PYQ and has no solved answer body
    if cat == "pyq" and not sol_body:
        return {"evidence_type": "unsolved_question", "clean_text": "", "is_answer_eligible": False}

    # Content-based rejection for misnamed PYQ / assignment sheets
    if lines and q_marker_count >= max(1, int(len(lines) * 0.45)) and not sol_body:
        if len(usable_sents) == 0:
            return {"evidence_type": "unsolved_question", "clean_text": "", "is_answer_eligible": False}
    if _MARKS_OR_EXAM_RE.search(raw) and not sol_body and len(usable_sents) < 2:
        return {"evidence_type": "unsolved_question", "clean_text": "", "is_answer_eligible": False}

    # Syllabus list detection (by category or content density)
    if cat == "syllabus" and len(usable_sents) == 0:
        return {"evidence_type": "syllabus_list", "clean_text": "", "is_answer_eligible": False}
    if syl_header_count >= 1 and len(usable_sents) == 0:
        return {"evidence_type": "syllabus_list", "clean_text": "", "is_answer_eligible": False}
    if len(lines) >= 2 and all(len(ln.split()) <= 9 for ln in lines) and len(usable_sents) == 0:
        return {"evidence_type": "syllabus_list", "clean_text": "", "is_answer_eligible": False}

    # If no usable declarative sentences survived filtering, it's metadata or non-answer text
    if not usable_sents:
        if _METADATA_LINE_RE.search(raw) or len(raw.split()) < 8:
            return {"evidence_type": "metadata", "clean_text": "", "is_answer_eligible": False}
        if q_marker_count > 0:
            return {"evidence_type": "unsolved_question", "clean_text": "", "is_answer_eligible": False}
        return {"evidence_type": "syllabus_list", "clean_text": "", "is_answer_eligible": False}

    clean = " ".join(usable_sents).strip()
    if _WORKED_EXAMPLE_RE.search(raw) and len(clean) >= 40:
        return {
            "evidence_type": "worked_example",
            "clean_text": clean,
            "is_answer_eligible": True,
        }
    return {
        "evidence_type": "explanatory_notes",
        "clean_text": clean,
        "is_answer_eligible": True,
    }


_ANAPHORA_START_RE = re.compile(
    r"^(?:this|these|that|those|it|its|they|their|because|since|thus|therefore|hence|however|whereas|while|unlike|consequently|additionally|furthermore|such|for\s+example)\b",
    re.IGNORECASE,
)


def filter_topic_sentences(
    text: str,
    topic_name: str,
    *,
    max_sentences: int = 4,
    min_kw: float = 0.12,
    min_vec: float = 0.40,
    section_matched: bool = False,
) -> list[str]:
    """Select only sentences relevant to topic_name (plus immediate anaphoric follow-ups).

    Prevents unrelated topics sitting on the same PDF page from leaking into
    Quiz, Viva, Flashcard, or Mentor evidence.
    """
    raw_sents = [
        re.sub(r"\s+", " ", s).strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", text or "")
        if is_usable_answer_sentence(s)
    ]
    if not raw_sents:
        return []
    if not (topic_name or "").strip():
        return raw_sents[:max_sentences]

    sim_mat, _ = compute_similarity_matrix([topic_name], raw_sents)
    scores: list[tuple[float, float, float, int]] = []
    for idx, sent in enumerate(raw_sents):
        vec = float(sim_mat[0, idx]) if sim_mat.size else 0.0
        kw = keyword_overlap_score(topic_name, sent)
        combined = 0.45 * vec + 0.55 * kw
        scores.append((combined, kw, vec, idx))

    if section_matched:
        # Within a confirmed heading-matched section, keep all usable sentences in reading order
        ranked = sorted(scores, key=lambda x: x[0], reverse=True)
        chosen = sorted(item[3] for item in ranked[:max_sentences])
        return [raw_sents[i] for i in chosen]

    relevant_idxs: set[int] = set()
    for _, kw, vec, idx in scores:
        if kw >= min_kw or vec >= min_vec:
            relevant_idxs.add(idx)

    # Preserve immediate anaphoric continuation sentences ("Because capacitors...", "This mechanism...")
    expanded_idxs = set(relevant_idxs)
    for idx in sorted(relevant_idxs):
        nxt = idx + 1
        if nxt < len(raw_sents) and _ANAPHORA_START_RE.match(raw_sents[nxt]):
            expanded_idxs.add(nxt)

    if not expanded_idxs:
        return []

    ranked = sorted(
        (s for s in scores if s[3] in expanded_idxs),
        key=lambda x: x[0],
        reverse=True,
    )
    chosen = sorted(item[3] for item in ranked[:max_sentences])
    return [raw_sents[i] for i in chosen]


def _extract_best_sentences(
    clean_text: str,
    topic_name: str,
    max_sentences: int = 2,
    *,
    section_matched: bool = False,
) -> str:
    selected = filter_topic_sentences(
        clean_text,
        topic_name,
        max_sentences=max_sentences,
        section_matched=section_matched,
    )
    return " ".join(selected).strip()


_GENERIC_HEADING_NOUNS = frozenset(
    {
        "algorithm", "algorithms", "theorem", "theorems", "protocol", "protocols",
        "property", "properties", "condition", "conditions", "method", "methods",
        "model", "models", "system", "systems", "structure", "structures",
        "function", "functions", "equation", "equations", "formula", "formulas",
        "problem", "problems", "example", "examples", "table", "analysis",
        "theory", "theories", "principle", "principles", "type", "types",
        "concept", "concepts", "law", "laws", "rule", "rules",
    }
)


def _heading_matches_topic(topic_name: str, heading: str | None) -> tuple[str, float]:
    """Classify a section heading against topic_name as 'match', 'conflict', or 'neutral'."""
    if not heading:
        return "neutral", 0.0
    h_clean = re.sub(r"\(\s*(?:cont(?:inued|\.?)|part\s+\d+)\s*\)", "", heading, flags=re.IGNORECASE).strip(" :-")
    # Strip generic prefix like "Worked Example:" when checking topic overlap
    h_core = re.sub(r"^(?:worked\s+example|example|table|note)\s*:\s*", "", h_clean, flags=re.IGNORECASE).strip()
    if not h_core or len(tokenize_keywords(h_core)) == 0:
        return "neutral", 0.0

    # Strip possessive "'s" before tokenizing so "Newton's" == "Newton" and "Ohm's" == "Ohm"
    t_for_tok = re.sub(r"'s\b", "", topic_name, flags=re.IGNORECASE)
    h_for_tok = re.sub(r"'s\b", "", h_core, flags=re.IGNORECASE)

    t_norm = re.sub(r"[^a-z0-9]+", " ", t_for_tok.lower()).strip()
    h_norm = re.sub(r"[^a-z0-9]+", " ", h_for_tok.lower()).strip()
    if t_norm == h_norm or (len(h_norm) >= 3 and h_norm in t_norm) or (len(t_norm) >= 3 and t_norm in h_norm):
        return "match", 1.0

    # Contextual generic-noun guard: headings sharing only generic category terms (Law, Theory,
    # Method, Principle, Rule, Model, System, Equation, Algorithm, Theorem) without any
    # distinguishing topic token must not match each other.
    t_specific = tokenize_keywords(t_for_tok) - _GENERIC_HEADING_NOUNS
    h_specific = tokenize_keywords(h_for_tok) - _GENERIC_HEADING_NOUNS
    if t_specific and h_specific and not (t_specific & h_specific):
        if heading.lower().startswith(("worked example", "example", "table")):
            return "neutral", 0.0
        return "conflict", 0.0

    kw_fwd = keyword_overlap_score(t_for_tok, h_for_tok)
    kw_rev = keyword_overlap_score(h_for_tok, t_for_tok)
    sim = score_topic_similarity(t_for_tok, h_for_tok)
    best = max(kw_fwd, kw_rev, sim)
    if best >= 0.45:
        return "match", best
    if heading.lower().startswith(("worked example", "example", "table")):
        return "neutral", best
    return "conflict", best


def _extract_heading_section_sentences(
    document_pages: Sequence[dict[str, object]],
    topic_name: str,
    max_sentences: int = 6,
) -> list[dict[str, object]]:
    """Conservatively capture declarative sentences sitting directly under a matching topic heading.

    Stops immediately at the next heading line or blank-separated new topic block so adjacent
    topics never bleed into the matched section.
    """
    if not document_pages or not (topic_name or "").strip():
        return []
    t_norm = re.sub(r"[^a-z0-9]+", " ", topic_name.lower()).strip()
    if len(t_norm) < 3:
        return []
    results: list[dict[str, object]] = []
    for p in document_pages:
        cat = str(p.get("category") or p.get("document_category") or "").strip().lower()
        if cat in ("syllabus", "pyq"):
            continue
        text = str(p.get("text_content") or "")
        if not text:
            continue
        lines = [ln.strip() for ln in text.splitlines()]
        in_section = False
        collected: list[str] = []
        for ln in lines:
            if not ln:
                if in_section and collected:
                    break
                continue
            is_heading = (
                len(ln.split()) <= 9
                and (ln.endswith(":") or not _has_explanatory_prose(ln))
                and not _METADATA_LINE_RE.search(ln)
            )
            if is_heading:
                h_norm = re.sub(r"[^a-z0-9]+", " ", ln.rstrip(":").lower()).strip()
                if in_section and collected:
                    break
                # Match heading using generalized heading matcher (rejects generic-noun-only collisions)
                if _heading_matches_topic(topic_name, ln.rstrip(":"))[0] == "match":
                    in_section = True
                    continue
                in_section = False
                continue
            if in_section:
                for s in re.split(r"(?<=[.!?])\s+", ln):
                    if is_usable_answer_sentence(s):
                        collected.append(s.strip())
                if len(collected) >= max_sentences:
                    break
        if collected:
            excerpt = " ".join(collected[:max_sentences]).strip()
            results.append(
                {
                    "document_id": p.get("document_id"),
                    "document_title": str(p.get("document_title") or "Notes"),
                    "page_number": int(p.get("page_number") or 1),
                    "category": cat or "notes",
                    "evidence_type": "explanatory_notes",
                    "score": 0.42,
                    "relevance": 0.30,
                    "excerpt": excerpt,
                    "clean_text": excerpt,
                    "section_matched": True,
                }
            )
    return results


def select_explanatory_evidence(
    topic_name: str,
    document_pages: Sequence[dict[str, object]],
    *,
    max_results: int = 5,
    max_sentences: int = 2,
    min_relevance: float = 0.14,
) -> list[dict[str, object]]:
    """Return ranked, answer-eligible explanatory passages matching topic_name.

    Strictly rejects unsolved questions, syllabus outlines, and metadata.
    Category is preserved on chunks when provided, while content analysis
    handles misleading filenames and solved PYQs.
    """
    if not document_pages or not (topic_name or "").strip():
        return []

    # Map document_title -> category when callers pass either "category" or "document_category"
    cat_by_doc: dict[str, str] = {}
    for p in document_pages:
        t = str(p.get("document_title") or "")
        c = str(p.get("category") or p.get("document_category") or "").strip().lower()
        if t and c:
            cat_by_doc[t] = c

    chunks = chunk_document_pages(document_pages, chunk_size=750, overlap=100, clean_content=True, merge_cross_page=True)
    if not chunks:
        return []

    # Classify each chunk by actual content first & evaluate heading-to-topic alignment
    candidates: list[tuple[object, dict[str, object], str, float]] = []
    has_heading_match = False
    for chunk in chunks:
        cat = cat_by_doc.get(chunk.document_title, "")
        info = classify_passage(chunk.text, category=cat, document_title=chunk.document_title)
        if not info["is_answer_eligible"]:
            continue
        clean_text = str(info["clean_text"])
        if not clean_text:
            continue
        h_status, h_score = _heading_matches_topic(topic_name, getattr(chunk, "section_heading", None))
        if h_status == "match":
            has_heading_match = True
        candidates.append((chunk, info, h_status, h_score))

    if not candidates:
        return []

    texts = [str(info["clean_text"]) for _, info, _, _ in candidates]
    sim_matrix, _ = compute_similarity_matrix([topic_name], texts)

    # Type priority bonus favors explanatory lecture notes & worked examples over solved PYQs
    priority_bonus = {
        "explanatory_notes": 0.12,
        "worked_example": 0.08,
        "solved_question": 0.02,
    }

    scored_results: list[dict[str, object]] = []
    for idx, (chunk, info, h_status, h_score) in enumerate(candidates):
        clean_text = str(info["clean_text"])
        vec = float(sim_matrix[0, idx]) if sim_matrix.size else 0.0
        kw = keyword_overlap_score(topic_name, clean_text)

        # Strict heading-scoped isolation:
        # 1. If matching sections exist, never pull from conflicting topic sections.
        # 2. Even without a matching heading, reject a conflicting topic section unless
        #    the body itself strongly discusses topic_name (kw >= 0.50).
        if h_status == "conflict":
            if has_heading_match or kw < 0.75:
                continue

        raw_rel = 0.50 * vec + 0.50 * kw
        if h_status == "match":
            raw_rel = max(raw_rel, 0.35 + 0.30 * h_score)
        if raw_rel < min_relevance:
            continue
        ev_type = str(info["evidence_type"])
        sec_heading = getattr(chunk, "section_heading", None)
        is_table_section = bool(sec_heading and sec_heading.lower().startswith("table"))
        evidence_role = "supporting_comparative" if is_table_section else "direct_explanatory"
        cat = cat_by_doc.get(chunk.document_title, "")
        cat_bonus = 0.06 if cat == "notes" else 0.0
        heading_bonus = 0.18 if h_status == "match" else (-0.08 if is_table_section else 0.0)
        total_score = raw_rel + priority_bonus.get(ev_type, 0.0) + cat_bonus + heading_bonus
        excerpt = _extract_best_sentences(
            clean_text,
            topic_name,
            max_sentences=max_sentences,
            section_matched=(h_status == "match"),
        )
        if not excerpt:
            continue
        scored_results.append(
            {
                "document_id": chunk.document_id,
                "document_title": chunk.document_title,
                "page_number": chunk.page_number,
                "page_end": getattr(chunk, "page_end", None) or chunk.page_number,
                "source_pages": list(getattr(chunk, "source_pages", ()) or (chunk.page_number,)),
                "section_heading": sec_heading,
                "category": cat or "unknown",
                "evidence_type": ev_type,
                "evidence_role": evidence_role,
                "score": round(total_score, 4),
                "relevance": round(raw_rel, 4),
                "excerpt": excerpt,
                "clean_text": excerpt,
                "cleaned_excerpt": excerpt,
                "original_excerpt": getattr(chunk, "raw_excerpt", "") or excerpt,
                "char_start": getattr(chunk, "char_start", 0),
                "char_end": getattr(chunk, "char_end", 0),
                "section_matched": (h_status == "match"),
            }
        )

    # Conservative fallback: if lexical/TF-IDF matching found nothing, check explicit topic headings
    # inside explanatory notes so paragraphs whose sentences omit the heading word still retrieve cleanly.
    if not scored_results:
        scored_results = _extract_heading_section_sentences(
            document_pages, topic_name, max_sentences=max(max_sentences, 4)
        )

    scored_results.sort(key=lambda r: r["score"], reverse=True)
    return scored_results[:max_results]
