"""Reusable academic content cleaning and structural section-parsing layer (Phase 8I.2).

Preserves original extracted page text untouched while producing cleaned text for
downstream chunking, evidence selection, quiz/flashcard grounding, and RAG.
"""

from __future__ import annotations

from collections import Counter
import re
from typing import Sequence

_PAGE_NUM_LINE_RE = re.compile(
    r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|\d+\s*/\s*\d+|-\s*\d+\s*-)\s*$",
    re.IGNORECASE,
)

# Matches trailing or pipe-delimited page chrome like:
# "Department of Computer Science | Page 1 of 2" or "CS301 | Page 2"
_CHROME_WITH_PAGE_RE = re.compile(
    r"(?:\|\s*page\s+\d+(?:\s+of\s+\d+)?\s*$|^\s*page\s+\d+\s+of\s+\d+\b)",
    re.IGNORECASE,
)

_EXPLICIT_BOILERPLATE_RE = re.compile(
    r"^\s*(?:synthetic\s+(?:test|practice)\s+material|ai\s+study\s+pal|"
    r"hncu-frm[-\d]*|review\s+date\s*:|course\s+code\s*:|subject\s+code\s*:|"
    r"max(?:imum)?\s+marks\s*:|total\s+pages\s*:)\b",
    re.IGNORECASE,
)

# Single-page header/footer title lines (short, no terminal period, ends with "Lecture Notes" / "Notes" / "Course Material")
_SINGLE_PAGE_HEADER_RE = re.compile(
    r"^\s*(?:[A-Z]{2,6}\s*\d{2,4}\b.*(?:lecture\s+notes|notes|course\s+material|handout)|"
    r".*\b(?:lecture\s+notes|course\s+material)\s*$)",
    re.IGNORECASE,
)

_DECORATIVE_SEP_RE = re.compile(r"^\s*[=\-_~*•·]{4,}\s*$")

_PROSE_TERMINAL_RE = re.compile(r"[.!?:\"'\)\]]\s*$")

_LIST_ITEM_RE = re.compile(r"^\s*(?:[•●▪◦\-*]|\d+[.)]|\([a-z0-9]{1,3}\))\s+", re.IGNORECASE)

_MATH_OR_TABLE_LINE_RE = re.compile(
    r"(?:\||=|\b(?:det|lim|sum|int|sin|cos|tan|log|ln|sqrt)\s*\(|"
    r"\b(?:O|Theta|Omega)\s*\(|->|=>|<=|>=|!=|±|×|÷|∑|∫|√|λ|α|β|θ)",
    re.IGNORECASE,
)

_NUMBERED_HEADING_RE = re.compile(
    r"^\s*(?:(?:unit|module|chapter|section|part)\s*[-–:]?\s*(?:\d+|[ivxlcdm]+)\b.*|"
    r"\d+(?:\.\d+){0,2}\s+[A-Z][A-Za-z0-9\s,&/\-()]{2,60})\s*$",
    re.IGNORECASE,
)

_CONTINUED_MARKER_RE = re.compile(r"\(\s*(?:cont(?:inued|\.?)|part\s+\d+)\s*\)", re.IGNORECASE)


def _normalize_edge_signature(line: str) -> str:
    """Normalize digits in candidate header/footer lines to detect multi-page repetition."""
    s = re.sub(r"\s+", " ", line.strip()).lower()
    return re.sub(r"\d+", "#", s)


def is_heading_line(line: str) -> bool:
    """Return True if a single line looks like an academic section/topic heading."""
    s = re.sub(r"\s+", " ", (line or "")).strip()
    if not s or len(s) > 100:
        return False
    if _LIST_ITEM_RE.match(s):
        return False
    if "|" in s or _MATH_OR_TABLE_LINE_RE.search(s):
        # Allow "Table: CPU Scheduling Comparison" or "Worked Example: ..."
        if not s.lower().startswith(("table:", "worked example:", "example:")):
            return False
    words = s.split()
    if len(words) > 11:
        return False
    # Colon-terminated heading: "Process vs Thread:", "Deadlock:", "Banker's Algorithm (continued):"
    if s.endswith(":") and len(words) <= 9:
        return True
    if _NUMBERED_HEADING_RE.match(s) and not s.endswith("."):
        return True
    # Short Title-Case or ALL-CAPS heading without terminal punctuation
    if not s.endswith((".", "?", "!", ";", ",")) and len(words) <= 7:
        cap_words = sum(1 for w in words if w[:1].isupper() or w.lower() in {"vs", "and", "or", "of", "the", "in", "for", "to", "&"})
        if cap_words == len(words) and any(w[:1].isupper() for w in words):
            return True
    return False


def _is_chrome_line(
    line: str,
    *,
    is_edge: bool,
    repeated_sigs: set[str],
    has_prose_body: bool,
) -> bool:
    """Decide conservatively whether a line is non-academic page chrome."""
    s = line.strip()
    if not s:
        return True
    if _DECORATIVE_SEP_RE.match(s):
        return True
    if _PAGE_NUM_LINE_RE.match(s):
        return True
    if _CHROME_WITH_PAGE_RE.search(s):
        return True
    if _EXPLICIT_BOILERPLATE_RE.match(s):
        return True
    sig = _normalize_edge_signature(s)
    if is_edge and sig in repeated_sigs:
        return True
    # Single-page header/footer heuristics ONLY at page edges when prose body exists,
    # and never strip genuine academic sentences (with verbs/periods > 8 words).
    if is_edge and has_prose_body:
        if _SINGLE_PAGE_HEADER_RE.match(s) and not s.endswith("."):
            return True
    return False


def clean_document_pages(pages: Sequence[dict[str, object]]) -> list[dict[str, object]]:
    """Clean extracted PDF pages while preserving original text in `raw_text`.

    Detects repeated headers/footers across pages of each document, strips page-number
    chrome, repairs hyphenated line wraps and broken prose wraps, and preserves
    headings, equations, tables, lists, and code blocks.
    """
    if not pages:
        return []

    # Group edge signatures per document_id to avoid cross-document interference
    by_doc: dict[object, list[dict[str, object]]] = {}
    for p in pages:
        by_doc.setdefault(p.get("document_id"), []).append(dict(p))

    repeated_by_doc: dict[object, set[str]] = {}
    for doc_id, doc_pages in by_doc.items():
        if len(doc_pages) < 2:
            repeated_by_doc[doc_id] = set()
            continue
        edge_counts: Counter[str] = Counter()
        for p in doc_pages:
            lines = [ln.strip() for ln in str(p.get("text_content") or "").splitlines() if ln.strip()]
            if not lines:
                continue
            edges = set()
            for ln in lines[:2] + lines[-2:]:
                if len(ln.split()) <= 14 and not ln.endswith("."):
                    edges.add(_normalize_edge_signature(ln))
            for sig in edges:
                edge_counts[sig] += 1
        threshold = max(2, (len(doc_pages) + 1) // 2)
        repeated_by_doc[doc_id] = {sig for sig, cnt in edge_counts.items() if cnt >= threshold}

    cleaned_pages: list[dict[str, object]] = []
    for p in pages:
        raw_text = str(p.get("text_content") or "")
        doc_id = p.get("document_id")
        repeated_sigs = repeated_by_doc.get(doc_id, set())

        raw_lines = raw_text.splitlines()
        non_empty_indices = [i for i, ln in enumerate(raw_lines) if ln.strip()]
        edge_indices = set(non_empty_indices[:2] + non_empty_indices[-2:]) if non_empty_indices else set()
        has_prose_body = len(non_empty_indices) >= 4

        kept_lines: list[str] = []
        removed_chrome: list[str] = []
        for idx, raw_ln in enumerate(raw_lines):
            ln = re.sub(r"[ \t]+", " ", raw_ln).strip()
            if not ln:
                if kept_lines and kept_lines[-1] != "":
                    kept_lines.append("")
                continue
            if _is_chrome_line(
                ln,
                is_edge=(idx in edge_indices),
                repeated_sigs=repeated_sigs,
                has_prose_body=has_prose_body,
            ):
                removed_chrome.append(ln)
                continue
            kept_lines.append(ln)

        # Repair hyphenated wraps and soft prose line wraps while keeping headings, tables, lists, equations
        repaired_lines: list[str] = []
        for ln in kept_lines:
            if ln == "":
                if repaired_lines and repaired_lines[-1] != "":
                    repaired_lines.append("")
                continue
            if not repaired_lines or repaired_lines[-1] == "":
                repaired_lines.append(ln)
                continue
            prev = repaired_lines[-1]
            # Rejoin hyphenated word wrap: "fragmen-" + "tation" -> "fragmentation"
            if prev.endswith("-") and len(prev) >= 3 and prev[-2].isalpha() and ln[:1].islower():
                repaired_lines[-1] = prev[:-1] + ln
                continue
            # Never unwrap across headings, list items, tables, or standalone math/code lines.
            # However, a wrapped prose sentence containing an inline '=' (e.g. "... 2^6 - 2 = 62\nusable host...")
            # should still unwrap when the next line starts lowercase prose.
            is_standalone_math_prev = _MATH_OR_TABLE_LINE_RE.search(prev) and not (
                len(prev.split()) >= 6 and sum(1 for w in prev.split() if w[:1].islower()) >= 3 and ln[:1].islower()
            )
            if (
                is_heading_line(prev)
                or is_heading_line(ln)
                or _LIST_ITEM_RE.match(ln)
                or "|" in prev
                or "|" in ln
                or is_standalone_math_prev
                or (_MATH_OR_TABLE_LINE_RE.search(ln) and not ln[:1].islower())
            ):
                repaired_lines.append(ln)
                continue
            # Join soft-wrapped prose lines only when it is a genuine wrap:
            # - next line starts lowercase (continuing mid-sentence), OR
            # - previous line ends with comma/continuation word (e.g. "of", "the", "and")
            if not _PROSE_TERMINAL_RE.search(prev):
                ends_with_connector = bool(
                    re.search(
                        r"(?:,|;|\b(?:and|or|of|the|a|an|to|in|on|at|for|with|by|from|that|which|as|is|are|was|were|be|into|via|than))\s*$",
                        prev,
                        re.IGNORECASE,
                    )
                )
                if ln[:1].islower() or ends_with_connector:
                    repaired_lines[-1] = f"{prev} {ln}"
                else:
                    repaired_lines.append(ln)
            else:
                repaired_lines.append(ln)

        cleaned_text = "\n".join(repaired_lines).strip()
        cleaned_pages.append(
            {
                **p,
                "raw_text": raw_text,
                "cleaned_text": cleaned_text,
                "text_content": cleaned_text,
                "removed_chrome_lines": removed_chrome,
            }
        )
    return cleaned_pages


def split_into_sections(text: str) -> list[dict[str, object]]:
    """Split cleaned page text into heading-scoped structural sections."""
    lines = (text or "").splitlines()
    sections: list[dict[str, object]] = []
    current_heading: str | None = None
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        buf.clear()
        if body or current_heading:
            sections.append(
                {
                    "heading": current_heading,
                    "is_continued": bool(current_heading and _CONTINUED_MARKER_RE.search(current_heading)),
                    "body": body,
                }
            )

    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            if buf and buf[-1] != "":
                buf.append("")
            continue
        if is_heading_line(stripped):
            # Keep "Worked Example: ..." or "Table: ..." attached if current section has no body yet,
            # otherwise start a sub-section (preserving parent context in heading if helpful).
            if buf and any(b.strip() for b in buf):
                flush()
            current_heading = stripped.rstrip(":").strip()
            continue
        buf.append(stripped)

    flush()
    return sections
