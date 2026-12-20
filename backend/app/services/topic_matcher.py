"""Centralized subject-specific topic identity & fuzzy/semantic matcher.

Prevents duplicate topic drift (e.g., "sram vs ram" vs "RAM- Static and Dynamic")
while preserving legitimate custom topics and flagging ambiguous matches.
"""

from __future__ import annotations

import re
from typing import Sequence

_STOP_WORDS = frozenset(
    {
        "a", "an", "and", "or", "the", "of", "in", "on", "for", "to", "with",
        "vs", "versus", "between", "types", "introduction", "intro", "basics",
        "unit", "chapter", "topic", "explain", "difference", "differences",
    }
)

_ABBREVIATION_EXPANSIONS: dict[str, list[str]] = {
    "sram": ["static", "ram"],
    "dram": ["dynamic", "ram"],
    "sdram": ["synchronous", "dynamic", "ram"],
    "rom": ["read", "only", "memory"],
    "prom": ["programmable", "read", "only", "memory"],
    "eprom": ["erasable", "programmable", "read", "only", "memory"],
    "eeprom": ["electrically", "erasable", "read", "only", "memory"],
    "ram": ["random", "access", "memory", "ram"],
    "kmap": ["karnaugh", "map"],
    "fsm": ["finite", "state", "machine"],
    "mux": ["multiplexer"],
    "demux": ["demultiplexer"],
    "ff": ["flip", "flop"],
    "alu": ["arithmetic", "logic", "unit"],
    "cpu": ["central", "processing", "unit"],
    "bcnf": ["boyce", "codd", "normal", "form"],
    "1nf": ["first", "normal", "form"],
    "2nf": ["second", "normal", "form"],
    "3nf": ["third", "normal", "form"],
    "fd": ["functional", "dependency"],
    "er": ["entity", "relationship"],
    "acid": ["atomicity", "consistency", "isolation", "durability"],
    "os": ["operating", "system"],
    "dbms": ["database", "management", "system"],
}


def normalize_topic_text(text: str) -> str:
    """Normalize punctuation, casing, and whitespace for topic comparisons."""
    s = (text or "").lower().strip()
    s = s.replace("k-map", "kmap").replace("flip-flop", "flip flop")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _topic_tokens(text: str, expand: bool = True) -> set[str]:
    norm = normalize_topic_text(text)
    tokens: set[str] = set()
    for raw in norm.split():
        if raw in _STOP_WORDS or len(raw) < 2:
            continue
        tokens.add(raw)
        if expand and raw in _ABBREVIATION_EXPANSIONS:
            tokens.update(_ABBREVIATION_EXPANSIONS[raw])
    return tokens


def score_topic_similarity(query: str, candidate: str) -> float:
    """Compute a deterministic [0, 1] similarity score combining exact, token & expansion overlap."""
    q_norm = normalize_topic_text(query)
    c_norm = normalize_topic_text(candidate)
    if not q_norm or not c_norm:
        return 0.0
    if q_norm == c_norm:
        return 1.0

    q_raw = _topic_tokens(query, expand=False)
    c_raw = _topic_tokens(candidate, expand=False)
    q_exp = _topic_tokens(query, expand=True)
    c_exp = _topic_tokens(candidate, expand=True)
    if not q_exp or not c_exp:
        return 0.0

    # Weighted Jaccard + containment (helps short queries like "sram vs ram" match "RAM- Static and Dynamic")
    inter_exp = len(q_exp & c_exp)
    union_exp = len(q_exp | c_exp)
    jaccard = inter_exp / union_exp if union_exp else 0.0
    containment = inter_exp / min(len(q_exp), len(c_exp)) if min(len(q_exp), len(c_exp)) else 0.0
    raw_overlap = len(q_raw & c_raw) / min(len(q_raw), len(c_raw)) if (q_raw and c_raw) else 0.0

    score = 0.40 * jaccard + 0.45 * containment + 0.15 * raw_overlap
    return round(min(1.0, score), 3)


def resolve_topic_name(
    query: str,
    canonical_topics: Sequence[dict[str, object] | str],
    auto_threshold: float = 0.72,
    confirm_threshold: float = 0.45,
) -> dict[str, object]:
    """Resolve a user-entered topic against canonical syllabus topics.

    Returns:
        {
          "query": str,
          "status": "exact" | "matched" | "ambiguous" | "custom",
          "canonical_id": int | None,
          "canonical_name": str | None,
          "confidence": float,
          "needs_confirmation": bool,
          "suggestions": list[dict],
        }
    """
    cleaned = (query or "").strip()
    if not cleaned:
        return {
            "query": "",
            "status": "custom",
            "canonical_id": None,
            "canonical_name": None,
            "confidence": 0.0,
            "needs_confirmation": False,
            "suggestions": [],
        }

    scored: list[dict[str, object]] = []
    for item in canonical_topics:
        if isinstance(item, str):
            cid, cname = None, item
        else:
            cid = item.get("id")
            cname = str(item.get("topic_name") or item.get("name") or "")
        if not cname.strip():
            continue
        score = score_topic_similarity(cleaned, cname)
        if score >= confirm_threshold:
            scored.append({"id": cid, "topic_name": cname, "confidence": score})

    scored.sort(key=lambda x: float(x["confidence"]), reverse=True)
    if not scored:
        return {
            "query": cleaned,
            "status": "custom",
            "canonical_id": None,
            "canonical_name": cleaned,
            "confidence": 0.0,
            "needs_confirmation": False,
            "suggestions": [],
        }

    top = scored[0]
    top_score = float(top["confidence"])
    if top_score == 1.0:
        return {
            "query": cleaned,
            "status": "exact",
            "canonical_id": top["id"],
            "canonical_name": top["topic_name"],
            "confidence": 1.0,
            "needs_confirmation": False,
            "suggestions": scored[:5],
        }

    # Ambiguous if two candidates are very close
    if len(scored) > 1 and (top_score - float(scored[1]["confidence"])) < 0.08 and top_score < 0.90:
        return {
            "query": cleaned,
            "status": "ambiguous",
            "canonical_id": None,
            "canonical_name": None,
            "confidence": top_score,
            "needs_confirmation": True,
            "suggestions": scored[:5],
        }

    if top_score >= auto_threshold:
        return {
            "query": cleaned,
            "status": "matched",
            "canonical_id": top["id"],
            "canonical_name": top["topic_name"],
            "confidence": top_score,
            "needs_confirmation": False,
            "suggestions": scored[:5],
        }

    return {
        "query": cleaned,
        "status": "ambiguous",
        "canonical_id": None,
        "canonical_name": None,
        "confidence": top_score,
        "needs_confirmation": True,
        "suggestions": scored[:5],
    }


def suggest_topics(
    query: str,
    canonical_topics: Sequence[dict[str, object] | str],
    limit: int = 6,
) -> list[dict[str, object]]:
    """Return autocomplete topic suggestions sorted by relevance."""
    cleaned = (query or "").strip()
    items = []
    for item in canonical_topics:
        if isinstance(item, str):
            cid, cname = None, item
        else:
            cid = item.get("id")
            cname = str(item.get("topic_name") or item.get("name") or "")
        if not cname.strip():
            continue
        score = score_topic_similarity(cleaned, cname) if cleaned else 0.5
        if not cleaned or score >= 0.25 or normalize_topic_text(cleaned) in normalize_topic_text(cname):
            items.append({"id": cid, "topic_name": cname, "confidence": score})
    items.sort(key=lambda x: (-float(x["confidence"]), str(x["topic_name"]).lower()))
    return items[:limit]


def deduplicate_topic_list(
    topics: Sequence[str],
    canonical_topics: Sequence[dict[str, object] | str] | None = None,
    threshold: float = 0.72,
) -> list[str]:
    """Deduplicate planner/revision topic names using canonical matching."""
    result: list[str] = []
    seen_norms: set[str] = set()
    canon = canonical_topics or []
    for raw in topics:
        name = (raw or "").strip()
        if not name:
            continue
        if canon:
            res = resolve_topic_name(name, canon, auto_threshold=threshold)
            if res["status"] in ("exact", "matched") and res["canonical_name"]:
                name = str(res["canonical_name"])
        norm = normalize_topic_text(name)
        if norm in seen_norms:
            continue
        seen_norms.add(norm)
        result.append(name)
    return result
