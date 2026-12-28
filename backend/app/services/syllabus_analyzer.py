"""Syllabus vs Notes Gap Analysis service.

Coverage Scoring Formula
------------------------
For each syllabus topic ``t`` and each document chunk ``c``:
    raw_score(t, c) = min(1.0, 0.50 * semantic_sim(t, c) + 0.50 * keyword_overlap(t, c))

Chunks are classified as either **explanatory** (lecture notes / textbooks) or
**assignment_mention** (tutorial sheets, problem sets, or question papers).
- If explanatory chunks reach ``>= 0.42``, status is ``"covered"`` (``coverage_type="explanatory"``).
- If explanatory chunks reach ``0.20..0.419``, status is ``"partial"`` (``coverage_type="explanatory"``).
- If no explanatory chunk reaches ``0.20`` but an assignment/question chunk reaches ``>= 0.20``,
  the topic is marked ``"partial"`` with ``coverage_type="assignment_mention"`` and its
  ``coverage_score`` is capped at ``0.39`` so assignment prompts are never mistaken for
  explanatory lecture coverage.
- Otherwise status is ``"missing"`` (``coverage_type="none"``).

Summary metrics:
- ``overall_coverage``: ``round((sum(coverage_score) / total_topics) * 100, 1)`` — continuous
  mean coverage across all topics (0.0–100.0%).
- ``covered_rate``: ``round((covered_count / total_topics) * 100, 1)`` — percentage of topics
  strictly classified as ``"covered"``.
"""

from __future__ import annotations

import re
from typing import Sequence

from app.services.nlp_service import (
    _stem_token,
    chunk_document_pages,
    compute_similarity_matrix,
    expand_academic_text,
    get_triggered_aliases,
    keyword_overlap_score,
    tokenize_keywords,
)

_ASSIGNMENT_TITLE_RE = re.compile(
    r"(?:assignment|tutorial|worksheet|problem\s*set|question\s*paper|\bpyq\b)",
    re.IGNORECASE,
)
_QUESTION_MARKER_RE = re.compile(r"(?:^|\n)\s*(?:Q\.?\s*\d+|\d+[.)])\s+", re.IGNORECASE)
_PROMPT_VERB_RE = re.compile(
    r"\b(?:explain|differentiate|compare|contrast|define|describe|discuss|write\s+short|draw|design|simplify|convert|derive|calculate|solve)\b",
    re.IGNORECASE,
)

SCORING_FORMULA_DOC = (
    "overall_coverage = mean(per-topic coverage_score) * 100; "
    "coverage_score = min(1.0, 0.50 * semantic_sim + 0.50 * keyword_overlap), "
    "capped at 0.39 for assignment-only mentions; "
    "covered >= 0.42 (explanatory), partial >= 0.20, missing < 0.20."
)


_OUTLINE_PREFIX_RE = re.compile(
    r"\b(?:course\s+outline|topics\s+to\s+read|syllabus\s+topics?|module\s+\d+\s+overview|agenda|will\s+be\s+discussed|table\s+of\s+contents)\b",
    re.IGNORECASE,
)
_EXPLANATORY_CUE_RE = re.compile(
    r"\b(?:is\s+a|is\s+an|are\s+|refers?\s+to|means|defined\s+as|ensures?|guarantees?|allows?|requires?|maintains?|selects?|establishes?|stores?|eliminates?|prevents?|causes?|organizes?|encapsulates?|divides?|represents?|measures?|simplifies?|locates?|solves?|equals?|because|therefore|whereas|where|while|when|using|via|for\s+example)\b",
    re.IGNORECASE,
)


def is_outline_or_mention_only_chunk(text: str) -> bool:
    """Detect syllabus outlines or topic-list chunks that mention terms without explaining them."""
    stripped = text.strip()
    if not stripped:
        return True
    has_outline_cue = bool(_OUTLINE_PREFIX_RE.search(stripped))
    has_explanation = bool(_EXPLANATORY_CUE_RE.search(stripped))
    comma_count = stripped.count(",")
    sentence_count = len([s for s in re.split(r"[.!?]+", stripped) if len(s.strip()) >= 12])
    if has_outline_cue and not has_explanation:
        return True
    if comma_count >= 3 and not has_explanation and sentence_count <= 2 and len(stripped.split()) <= 35:
        return True
    return False


def is_assignment_or_question_chunk(
    title: str,
    text: str,
    category: str = "",
) -> bool:
    """Detect whether a document chunk is an assignment/question sheet rather than lecture notes."""
    if category.strip().lower() in {"pyq", "assignment", "question_paper"}:
        return True
    if _ASSIGNMENT_TITLE_RE.search(title or ""):
        return True
    q_markers = len(_QUESTION_MARKER_RE.findall(text))
    prompt_hits = len(_PROMPT_VERB_RE.findall(text))
    if q_markers >= 2 and (prompt_hits >= 2 or "?" in text):
        return True
    if "tutorial sheet" in text.lower() and prompt_hits >= 1:
        return True
    return False


_GENERIC_TOPIC_TERMS = frozenset({
    "system", "systems", "model", "models", "method", "methods", "algorithm", "algorithms",
    "theorem", "series", "control", "management", "scheduling", "resolution", "analysis",
    "design", "theory", "concepts", "basics", "overview", "introduction", "fundamentals",
    "properties", "structures", "operations", "techniques", "protocols", "layers",
    "conversion", "minimization", "counters", "machines", "tables", "trees", "search", "sort",
    "minimum", "maximum", "local", "global", "primary", "secondary",
})
_GENERIC_TOPIC_STEMS = frozenset({_stem_token(w) for w in _GENERIC_TOPIC_TERMS} | set(_GENERIC_TOPIC_TERMS))


def _extract_subtopic_parts(topic_name: str) -> list[str]:
    """Extract explicit enumerated subtopics from parenthetical lists like '(1NF, 2NF, 3NF, BCNF)' or '(BFS and DFS)'."""
    parts: list[str] = []
    paren = re.search(r"\(([^)]+)\)", topic_name)
    if paren:
        inner = paren.group(1).strip()
        if "," in inner:
            for p in inner.split(","):
                cleaned = p.strip()
                if len(cleaned) >= 2:
                    parts.append(cleaned)
        elif " and " in inner.lower():
            for p in re.split(r"\s+and\s+", inner, flags=re.IGNORECASE):
                cleaned = p.strip()
                if len(cleaned) >= 2:
                    parts.append(cleaned)
    return parts


def _is_brief_stub_chunk(text: str) -> bool:
    """Detect 1-line/single-sentence stubs lacking explanatory depth, formulas, or examples."""
    stripped = (text or "").strip()
    sentences = [s for s in re.split(r"[.!?]+", stripped) if len(s.strip()) >= 10]
    words = stripped.split()
    has_formula_or_rel = bool(
        re.search(r"(?:[A-Za-z0-9\)]\s*=\s*[A-Za-z0-9\(\s]*[+\-*/^]|O\(|->|\bwhereas\b|\bbecause\b|\bfor\s+example\b|\bsteps?\b|\bconsists?\s+of\b)", stripped, re.IGNORECASE)
    )
    return len(sentences) <= 1 and len(words) <= 13 and len(stripped) < 76 and not has_formula_or_rel


def _has_distinctive_topic_match(topic_name: str, chunk_text: str) -> bool:
    """Ensure broad generic words alone (e.g. 'scheduling', 'theorem') cannot match an unrelated topic."""
    raw_toks = tokenize_keywords(topic_name)
    c_toks = tokenize_keywords(expand_academic_text(chunk_text))
    if not raw_toks:
        return False
    distinctive = {t for t in raw_toks if t not in _GENERIC_TOPIC_STEMS and len(t) >= 3}
    if distinctive:
        if distinctive & c_toks:
            return True
        # Allow exact full multi-word abbreviation expansion (e.g. "dns" -> "domain name system")
        exp = expand_academic_text(topic_name).lower()
        c_low = (chunk_text or "").lower()
        return any(
            alias in c_low and alias not in _GENERIC_TOPIC_STEMS
            for alias in re.findall(r"[a-z]{3,}(?:\s+[a-z]{3,}){1,2}", exp)
            if alias not in topic_name.lower()
        )
    return bool(raw_toks & c_toks)


def _is_incidental_mention(topic_name: str, chunk_text: str) -> bool:
    """Detect when a single-concept topic is only mentioned once incidentally inside another topic's definition."""
    t_toks = tokenize_keywords(topic_name)
    distinctive = [t for t in t_toks if t not in _GENERIC_TOPIC_STEMS and len(t) >= 4]
    if len(distinctive) != 1:
        return False
    term = distinctive[0]
    c_low = (chunk_text or "").lower()
    lead = " ".join(c_low.split()[:4])
    if term[:6] in lead:
        return False
    hits = len(re.findall(re.escape(term[:6]), c_low))
    return hits <= 1


def analyze_topics_against_notes(
    units: Sequence[dict[str, object]],
    note_pages: Sequence[dict[str, object]],
) -> dict[str, object]:
    """Compare extracted/edited syllabus topics against note chunks."""
    flat_topics: list[dict[str, object]] = []
    for unit_idx, unit in enumerate(units, start=1):
        unit_name = str(unit.get("unit_name") or f"Unit {unit_idx}").strip()
        unit_order = int(unit.get("unit_order") or unit_idx)
        for raw_topic in unit.get("topics") or []:
            topic_name = str(raw_topic).strip()
            if topic_name:
                flat_topics.append(
                    {
                        "unit_name": unit_name,
                        "unit_order": unit_order,
                        "topic_name": topic_name,
                    }
                )

    if not flat_topics:
        return {
            "topics": [],
            "overall_coverage": 0.0,
            "covered_rate": 0.0,
            "covered_count": 0,
            "partial_count": 0,
            "missing_count": 0,
            "assignment_only_count": 0,
            "total_topics": 0,
            "method_used": "none",
            "scoring_formula": SCORING_FORMULA_DOC,
        }

    page_categories = {
        (int(p["document_id"]), int(p["page_number"])): str(p.get("category") or "")
        for p in note_pages
        if "document_id" in p and "page_number" in p
    }

    chunks = chunk_document_pages(note_pages)
    if not chunks:
        results = [
            {
                **t,
                "status": "missing",
                "coverage_type": "none",
                "coverage_score": 0.0,
                "matched_references": [],
                "recommendation": (
                    f"No extractable text found in selected notes. Upload readable notes covering '{t['topic_name']}'."
                ),
            }
            for t in flat_topics
        ]
        return {
            "topics": results,
            "overall_coverage": 0.0,
            "covered_rate": 0.0,
            "covered_count": 0,
            "partial_count": 0,
            "missing_count": len(results),
            "assignment_only_count": 0,
            "total_topics": len(results),
            "method_used": "keyword",
            "scoring_formula": SCORING_FORMULA_DOC,
        }

    chunk_is_assignment = [
        is_assignment_or_question_chunk(
            c.document_title,
            c.text,
            page_categories.get((c.document_id, c.page_number), ""),
        )
        for c in chunks
    ]
    chunk_is_outline = [is_outline_or_mention_only_chunk(c.text) for c in chunks]

    queries = [t["topic_name"] for t in flat_topics]
    corpus = [c.text for c in chunks]
    sim_matrix, method_used = compute_similarity_matrix(queries, corpus)

    results: list[dict[str, object]] = []
    covered_count = 0
    partial_count = 0
    missing_count = 0
    assignment_only_count = 0
    total_score = 0.0

    for idx, topic in enumerate(flat_topics):
        topic_name = topic["topic_name"]
        scored_chunks: list[tuple[float, int]] = []
        best_explanatory = 0.0
        best_mention_only = 0.0
        best_assignment = 0.0
        best_vec_sim = 0.0
        best_kw_sim = 0.0
        best_chunk_idx: int | None = None
        for c_idx, chunk in enumerate(chunks):
            vec_sim = float(sim_matrix[idx, c_idx])
            kw_sim = keyword_overlap_score(topic_name, chunk.text)
            has_distinctive = _has_distinctive_topic_match(topic_name, chunk.text)
            # Prevent unrelated paragraphs from inflating coverage when distinctive topic terms are absent
            if not has_distinctive:
                combined = min(0.18, 0.25 * vec_sim)
            elif _is_incidental_mention(topic_name, chunk.text):
                combined = min(0.18, 0.30 * vec_sim)
            elif kw_sim == 0.0 and vec_sim < 0.22:
                combined = 0.0
            else:
                combined = min(1.0, 0.50 * vec_sim + 0.50 * kw_sim)
            scored_chunks.append((combined, c_idx))
            if combined > max(best_explanatory, best_mention_only, best_assignment):
                best_vec_sim = vec_sim
                best_kw_sim = kw_sim
                best_chunk_idx = c_idx
            if chunk_is_assignment[c_idx]:
                if combined > best_assignment:
                    best_assignment = combined
            elif chunk_is_outline[c_idx]:
                if combined > best_mention_only:
                    best_mention_only = combined
            else:
                if combined > best_explanatory:
                    best_explanatory = combined

        scored_chunks.sort(key=lambda item: item[0], reverse=True)

        refs = []
        seen_doc_pages: set[tuple[int, int]] = set()
        for score, c_idx in scored_chunks:
            if score < 0.15 or len(refs) >= 2:
                continue
            chunk = chunks[c_idx]
            key = (chunk.document_id, chunk.page_number)
            if key in seen_doc_pages:
                continue
            seen_doc_pages.add(key)
            excerpt = chunk.text[:220].replace("\n", " ").strip()
            if len(chunk.text) > 220:
                excerpt += "..."
            refs.append(
                {
                    "document_id": chunk.document_id,
                    "document_title": chunk.document_title,
                    "page_number": chunk.page_number,
                    "score": round(score, 3),
                    "source_kind": "assignment" if chunk_is_assignment[c_idx] else "notes",
                    "excerpt": excerpt,
                }
            )

        best_is_stub = bool(
            best_chunk_idx is not None
            and not chunk_is_assignment[best_chunk_idx]
            and not chunk_is_outline[best_chunk_idx]
            and _is_brief_stub_chunk(chunks[best_chunk_idx].text)
        )
        subparts = _extract_subtopic_parts(topic_name)
        missing_subparts: list[str] = []
        if subparts and best_explanatory >= 0.20:
            # Check subtopic coverage only against chunks actually relevant to this topic
            all_expl_text = " ".join(
                c.text for ci, c in enumerate(chunks)
                if not chunk_is_assignment[ci] and not chunk_is_outline[ci] and scored_chunks[ci][0] >= 0.25
            )
            expl_toks = tokenize_keywords(expand_academic_text(all_expl_text))
            for sp in subparts:
                sp_raw_toks = tokenize_keywords(sp)
                sp_exp_toks = tokenize_keywords(expand_academic_text(sp))
                if sp_raw_toks and not (sp_raw_toks & expl_toks) and not (sp_exp_toks <= expl_toks):
                    missing_subparts.append(sp)

        if best_explanatory >= 0.42 and not best_is_stub and not missing_subparts:
            best_score = round(best_explanatory, 3)
            status = "covered"
            coverage_type = "explanatory"
            explanation_depth = "explanatory"
            covered_count += 1
            ref_label = (
                f"{refs[0]['document_title']} (p. {refs[0]['page_number']})"
                if refs
                else "selected notes"
            )
            coverage_reason = f"Explanatory lecture prose matched '{topic_name}' with score {best_score}."
            recommendation = f"Covered in {ref_label}. Review key definitions and practice problems."
        elif best_explanatory >= 0.20:
            best_score = round(min(0.39, best_explanatory) if (best_is_stub or missing_subparts) else best_explanatory, 3)
            status = "partial"
            coverage_type = "brief_stub" if best_is_stub else ("incomplete_subtopics" if missing_subparts else "explanatory")
            explanation_depth = "insufficient_explanation"
            partial_count += 1
            ref_hint = (
                f" (see {refs[0]['document_title']}, p. {refs[0]['page_number']})"
                if refs
                else ""
            )
            if missing_subparts:
                coverage_reason = f"Subtopics missing from explanatory notes: {', '.join(missing_subparts[:4])}."
            elif best_is_stub:
                coverage_reason = f"Found only a brief 1-line stub for '{topic_name}' without sufficient explanatory depth."
            else:
                coverage_reason = f"Found partial or brief coverage (score {best_score}) without full topic depth."
            recommendation = f"Partially covered{ref_hint}. Expand your notes with deeper explanations and worked examples for '{topic_name}'."
        elif best_mention_only >= 0.20:
            best_score = round(min(0.34, best_mention_only), 3)
            status = "partial"
            coverage_type = "mention_only"
            explanation_depth = "mention_only"
            partial_count += 1
            coverage_reason = f"'{topic_name}' is only mentioned in an outline or topic list without explanatory prose."
            recommendation = f"Only listed as a topic mention in notes. Add definitions and explanations for '{topic_name}'."
        elif best_assignment >= 0.20:
            best_score = round(min(0.39, best_assignment), 3)
            status = "partial"
            coverage_type = "assignment_mention"
            explanation_depth = "assignment_mention"
            partial_count += 1
            assignment_only_count += 1
            ref_label = (
                f"{refs[0]['document_title']}, p. {refs[0]['page_number']}"
                if refs
                else "assignment sheet"
            )
            coverage_reason = f"'{topic_name}' appears only in an assignment or question sheet ({ref_label})."
            recommendation = (
                f"Mentioned only in assignment/problem sheet ({ref_label}), not explained in lecture notes. "
                f"Upload explanatory notes for '{topic_name}'."
            )
        else:
            best_score = round(max(best_explanatory, best_mention_only, best_assignment), 3)
            status = "missing"
            coverage_type = "none"
            explanation_depth = "none"
            missing_count += 1
            coverage_reason = f"No relevant explanatory or assignment match met the 0.20 evidence threshold."
            recommendation = f"Not found in selected notes. Study '{topic_name}' from your textbook or upload dedicated lecture notes."

        total_score += best_score
        matched_tokens: list[str] = []
        aliases_triggered: list[str] = []
        if best_chunk_idx is not None:
            best_txt = chunks[best_chunk_idx].text
            matched_tokens = sorted(
                tokenize_keywords(expand_academic_text(topic_name))
                & tokenize_keywords(expand_academic_text(best_txt))
            )[:8]
            aliases_triggered = sorted(
                set(get_triggered_aliases(topic_name)) & set(get_triggered_aliases(best_txt))
            )
        results.append(
            {
                **topic,
                "status": status,
                "coverage_type": coverage_type,
                "explanation_depth": explanation_depth,
                "coverage_score": best_score,
                "coverage_reason": coverage_reason,
                "match_diagnostics": {
                    "vec_sim": round(best_vec_sim, 3),
                    "kw_sim": round(best_kw_sim, 3),
                    "matched_tokens": matched_tokens,
                    "aliases_triggered": aliases_triggered,
                },
                "matched_references": refs,
                "recommendation": recommendation,
            }
        )

    overall_coverage = round((total_score / len(results)) * 100, 1)
    covered_rate = round((covered_count / len(results)) * 100, 1)
    return {
        "topics": results,
        "overall_coverage": overall_coverage,
        "covered_rate": covered_rate,
        "covered_count": covered_count,
        "partial_count": partial_count,
        "missing_count": missing_count,
        "assignment_only_count": assignment_only_count,
        "total_topics": len(results),
        "method_used": method_used,
        "scoring_formula": SCORING_FORMULA_DOC,
    }
