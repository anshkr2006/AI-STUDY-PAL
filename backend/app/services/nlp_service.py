"""Centralized NLP, chunking, similarity, and optional AI service layer."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
        "he", "in", "is", "it", "its", "of", "on", "or", "that", "the", "to",
        "was", "were", "will", "with", "unit", "module", "chapter", "topic",
        "introduction", "overview", "basics", "concepts", "study", "using",
    }
)

UNIT_NUMBER_RE = re.compile(
    r"^unit\s*(?:number|no\.?)?\s*[:\-]?\s*([ivxlcdm\d]+)\s*$",
    re.IGNORECASE,
)
UNIT_HEADER_RE = re.compile(
    r"^(?:unit|module|chapter|part|section)\s*[-–:]?\s*([ivxlcdm\d]+)\s*[-–:.]\s*(.+)$",
    re.IGNORECASE,
)
TEMPLATE_STOP_RE = re.compile(
    r"^(?:\d+\.\s*)?(?:brief description of self-learning|books recommended|textbooks|reference books|practical content|course outcomes|co-po mapping)\b",
    re.IGNORECASE,
)
TEMPLATE_SKIP_RE = re.compile(
    r"^(?:no\.?\s*of\s*hours|content\s*summary|course\s*template|title\s*:)\b",
    re.IGNORECASE,
)


def extract_syllabus_units_and_topics(
    pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Extract structured units and topics from syllabus page texts."""
    units: list[dict[str, object]] = []
    current_unit: dict[str, object] | None = None
    reading_title = False
    reading_summary = False

    def flush_unit() -> None:
        nonlocal current_unit
        if current_unit and current_unit["topics"]:
            units.append(current_unit)
        current_unit = None

    def add_topics_from_text(block_text: str) -> None:
        if current_unit is None:
            return
        # Rejoin hyphenated line breaks (e.g., UV-\nEPROM -> UV-EPROM)
        normalized = re.sub(r"-\s*\n\s*", "-", block_text)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        cleaned = re.sub(r"^(?:[\s•●▪◦\-*]+|\d+[.)]\s+)+", "", normalized).strip()
        if not cleaned or len(cleaned) < 3:
            return
        # Split on list-item boundaries (e.g. " 2. ", " 3) ") BEFORE sentence-period splitting
        # so trailing list numbers never leak onto the previous topic while preserving terms
        # like "RAID 5", "8085", "Excess-3", "IPv4", "3NF", "4-bit adder".
        clauses = re.split(r"(?:[;•|]+|\s+\d+[.)]\s+|\.\s+)", cleaned)
        for clause in clauses:
            active_category: str | None = None
            for part in re.split(r",\s+", clause):
                topic = re.sub(r"\s+", " ", part).strip(" .:-")
                if not topic or topic.isdigit():
                    continue
                if ":" in topic:
                    prefix, rest = topic.split(":", 1)
                    prefix_clean = prefix.strip()
                    rest_clean = rest.strip()
                    if len(prefix_clean) <= 35:
                        active_category = prefix_clean
                    if len(rest_clean) >= 1 and len(prefix_clean) <= 35:
                        topic = f"{prefix_clean}: {rest_clean}"
                elif len(topic) <= 2 and active_category:
                    topic = f"{active_category}: {topic}"

                is_single_letter_topic = len(topic) == 1 and topic.isalpha() and topic.isupper()
                if (3 <= len(topic) <= 180 or is_single_letter_topic) and not topic.isdigit():
                    if topic not in current_unit["topics"]:
                        current_unit["topics"].append(topic)

    summary_lines: list[str] = []

    _CONTINUATION_END_RE = re.compile(r"(?:[-,:/]|(?:\b(?:and|or|of|for|to|with|in|on|by|from|vs|versus)))\s*$", re.IGNORECASE)

    def flush_summary() -> None:
        if not summary_lines:
            return
        # Preserve distinct line-delimited topics; only join genuine wrapped continuations.
        merged_blocks: list[str] = []
        for raw in summary_lines:
            ln = raw.strip()
            if not ln:
                continue
            is_bullet_or_num = bool(re.match(r"^(?:[•●▪◦\-*]|\d+[.)])\s+", ln))
            if (
                merged_blocks
                and not is_bullet_or_num
                and (
                    _CONTINUATION_END_RE.search(merged_blocks[-1])
                    or (ln[0].islower() and not merged_blocks[-1].endswith((".", ";")))
                )
            ):
                if merged_blocks[-1].endswith("-"):
                    merged_blocks[-1] = merged_blocks[-1] + ln
                else:
                    merged_blocks[-1] = f"{merged_blocks[-1]} {ln}"
            else:
                merged_blocks.append(ln)
        for blk in merged_blocks:
            add_topics_from_text(blk)
        summary_lines.clear()

    stop_parsing = False
    for page in pages:
        if stop_parsing:
            break
        text = str(page.get("text_content") or "")
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if units and TEMPLATE_STOP_RE.match(line):
                flush_summary()
                flush_unit()
                stop_parsing = True
                break

            num_match = UNIT_NUMBER_RE.match(line)
            if num_match:
                flush_summary()
                flush_unit()
                unit_num = num_match.group(1)
                current_unit = {
                    "unit_name": f"Unit {unit_num}",
                    "unit_order": len(units) + 1,
                    "topics": [],
                }
                reading_title = True
                reading_summary = False
                continue

            hdr_match = UNIT_HEADER_RE.match(line)
            if hdr_match and len(line) < 100:
                flush_summary()
                flush_unit()
                unit_num = hdr_match.group(1)
                unit_title = hdr_match.group(2).strip(" -:")
                current_unit = {
                    "unit_name": f"Unit {unit_num}: {unit_title}"[:180],
                    "unit_order": len(units) + 1,
                    "topics": [],
                }
                reading_title = False
                reading_summary = True
                continue

            if current_unit is None:
                continue

            if line.lower().startswith("title:"):
                title_part = line.split(":", 1)[1].strip()
                if title_part:
                    current_unit["unit_name"] = f"{current_unit['unit_name']}: {title_part}"[:180]
                reading_title = True
                reading_summary = False
                continue

            if line.lower().startswith("no. of hours") or line.lower().startswith("no of hours"):
                reading_title = False
                reading_summary = False
                continue

            if line.lower().startswith("content summary"):
                reading_title = False
                reading_summary = True
                after_colon = line.split(":", 1)[1].strip() if ":" in line else ""
                if after_colon:
                    summary_lines.append(after_colon)
                continue

            if reading_title and not TEMPLATE_SKIP_RE.match(line):
                current_unit["unit_name"] = f"{current_unit['unit_name']} {line}"[:180]
                continue

            if reading_summary and not TEMPLATE_SKIP_RE.match(line):
                summary_lines.append(line)

    flush_summary()
    flush_unit()

    # Fallback for unstructured syllabi without explicit Unit headers
    if not units:
        fallback_unit = {"unit_name": "General Syllabus", "unit_order": 1, "topics": []}
        current_unit = fallback_unit
        for page in pages:
            for raw_line in str(page.get("text_content") or "").splitlines():
                line = raw_line.strip()
                if line and not TEMPLATE_SKIP_RE.match(line):
                    add_topics_from_text(line)
        if fallback_unit["topics"]:
            units.append(fallback_unit)

    return units


@dataclass
class TextChunk:
    """Represents a chunk of text from a specific document and page."""

    document_id: int
    document_title: str
    page_number: int
    text: str


_ACADEMIC_ALIAS_PAIRS: tuple[tuple[str, str], ...] = (
    ("bcnf", "boyce-codd normal form boyce codd"),
    ("3nf", "third normal form"),
    ("2nf", "second normal form"),
    ("1nf", "first normal form"),
    ("2pl", "two-phase locking two phase locking"),
    ("acid", "atomicity consistency isolation durability"),
    ("os", "operating system"),
    ("cpu", "central processing unit"),
    ("sjf", "shortest job first"),
    ("fcfs", "first come first served"),
    ("tlb", "translation lookaside buffer"),
    ("lru", "least recently used"),
    ("fifo", "first in first out"),
    ("pcb", "process control block"),
    ("tcp", "transmission control protocol"),
    ("udp", "user datagram protocol"),
    ("ip", "internet protocol"),
    ("dns", "domain name system"),
    ("arp", "address resolution protocol"),
    ("http", "hypertext transfer protocol"),
    ("k-map", "karnaugh map kmap"),
    ("kmap", "karnaugh map k-map"),
    ("mux", "multiplexer"),
    ("alu", "arithmetic logic unit"),
    ("uv-eprom", "ultraviolet erasable programmable read-only memory eprom"),
    ("eprom", "erasable programmable read-only memory uv-eprom"),
    ("eeprom", "electrically erasable programmable read-only memory"),
    ("sram", "static ram static random access memory"),
    ("dram", "dynamic ram dynamic random access memory"),
    ("bfs", "breadth-first search breadth first search"),
    ("dfs", "depth-first search depth first search"),
    ("avl", "adelson-velsky landis balanced binary search tree"),
    ("lps", "longest prefix suffix"),
    ("dag", "directed acyclic graph"),
    ("rotary position encoder", "rotary encoder"),
    ("moore", "moore machine moore model"),
    ("mealy", "mealy machine mealy model"),
)


def expand_academic_text(text: str) -> str:
    """Append canonical academic alias expansions when abbreviations or full terms appear."""
    lower = text.lower()
    expansions: list[str] = []
    for abbr, full_form in _ACADEMIC_ALIAS_PAIRS:
        abbr_pat = rf"\b{re.escape(abbr)}s?\b"
        words = full_form.split()
        if re.search(abbr_pat, lower):
            expansions.append(full_form)
        elif full_form in lower or (len(words) >= 2 and all(w in lower for w in words[:2])):
            expansions.append(abbr)
    if not expansions:
        return text
    return f"{text} {' '.join(expansions)}"


def get_triggered_aliases(text: str) -> list[str]:
    """Return canonical alias keys triggered by text (for match diagnostics)."""
    lower = text.lower()
    hits: list[str] = []
    for abbr, full_form in _ACADEMIC_ALIAS_PAIRS:
        abbr_pat = rf"\b{re.escape(abbr)}s?\b"
        words = full_form.split()
        if re.search(abbr_pat, lower) or full_form in lower or (
            len(words) >= 2 and all(w in lower for w in words[:2])
        ):
            hits.append(abbr)
    return hits


def get_semantic_backend_info() -> dict[str, object]:
    """Report installed local semantic backends without loading heavyweight models."""
    import importlib.util

    return {
        "sentence_transformers_installed": bool(importlib.util.find_spec("sentence_transformers")),
        "torch_installed": bool(importlib.util.find_spec("torch")),
        "onnxruntime_installed": bool(importlib.util.find_spec("onnxruntime")),
        "local_embeddings_enabled": os.getenv("ENABLE_LOCAL_EMBEDDINGS", "false").lower() == "true",
        "fallback_method": "tfidf+char_ngram+alias",
    }


def _stem_token(token: str) -> str:
    """Apply lightweight plural/suffix normalization for offline matching."""
    if len(token) >= 8 and token.endswith("ization"):
        return token[:-7] + "ize"
    if len(token) >= 7 and token.endswith("izing"):
        return token[:-3] + "e"
    if len(token) >= 7 and token.endswith("ation"):
        return token[:-5]
    if len(token) >= 6 and token.endswith("ing"):
        return token[:-3]
    if len(token) >= 6 and token.endswith("ed"):
        return token[:-2]
    if len(token) >= 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) >= 5 and token.endswith("es") and not token.endswith("ses"):
        return token[:-2]
    if len(token) >= 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize_keywords(text: str) -> set[str]:
    """Extract normalized meaningful keywords (including hyphenated terms) from text."""
    tokens = re.findall(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)+|[a-zA-Z0-9]{2,}", text.lower())
    return {_stem_token(t) for t in tokens if t not in STOPWORDS}


def keyword_overlap_score(query: str, target: str) -> float:
    """Compute fraction of query keywords present in target text (with alias & compound support)."""
    q_tokens = tokenize_keywords(query)
    if not q_tokens:
        return 0.0
    t_tokens = tokenize_keywords(expand_academic_text(target))
    if not t_tokens:
        return 0.0

    q_expanded_tokens = tokenize_keywords(expand_academic_text(query))
    matched = 0.0
    for qt in q_tokens:
        if qt in t_tokens:
            matched += 1.0
        elif "-" in qt:
            parts = qt.split("-")
            # Guard single-letter-prefixed compound terms (e.g. k-map, b-tree, d-latch)
            # so they never match unrelated generic second words (like verb "maps").
            if len(parts[0]) == 1 and parts[0].isalpha():
                full_phrase = " ".join(parts)
                if full_phrase in expand_academic_text(target).lower():
                    matched += 1.0
                continue
            sub_parts = [
                _stem_token(p)
                for p in parts
                if len(p) >= 3 and p not in STOPWORDS
            ]
            if sub_parts and any(sp in t_tokens for sp in sub_parts):
                matched += 0.7
    base_score = matched / len(q_tokens)
    if q_expanded_tokens != q_tokens:
        exp_hits = sum(1 for t in q_expanded_tokens if t in t_tokens)
        exp_score = exp_hits / len(q_expanded_tokens)
        base_score = max(base_score, min(1.0, exp_score * 1.15))
    return min(1.0, base_score)


def chunk_document_pages(
    pages: Sequence[dict[str, object]],
    chunk_size: int = 750,
    overlap: int = 120,
) -> list[TextChunk]:
    """Split document pages into overlapping chunks while preserving page numbers."""
    chunks: list[TextChunk] = []
    for page in pages:
        text = str(page.get("text_content") or "").strip()
        if not text:
            continue
        doc_id = int(page["document_id"])
        doc_title = str(page.get("document_title") or "Document")
        page_num = int(page["page_number"])

        if len(text) <= chunk_size:
            chunks.append(TextChunk(doc_id, doc_title, page_num, text))
            continue

        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append(TextChunk(doc_id, doc_title, page_num, chunk_text))
            if end >= len(text):
                break
            start = max(0, end - overlap)

    return chunks


_EMBEDDING_MODEL = None
_EMBEDDING_CHECKED = False


def _get_embedding_model():
    """Lazily load SentenceTransformer if installed and enabled."""
    global _EMBEDDING_MODEL, _EMBEDDING_CHECKED
    if _EMBEDDING_CHECKED:
        return _EMBEDDING_MODEL
    _EMBEDDING_CHECKED = True
    if os.getenv("ENABLE_LOCAL_EMBEDDINGS", "false").lower() != "true":
        return None
    try:
        from sentence_transformers import SentenceTransformer

        model_name = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
        _EMBEDDING_MODEL = SentenceTransformer(model_name)
    except Exception:
        _EMBEDDING_MODEL = None
    return _EMBEDDING_MODEL


def compute_similarity_matrix(
    queries: list[str],
    corpus: list[str],
) -> tuple[np.ndarray, str]:
    """Compute query-to-corpus similarity matrix using embeddings or TF-IDF fallback."""
    if not queries or not corpus:
        return np.zeros((len(queries), len(corpus))), "keyword"

    # Prefer lightweight offline ONNX neural embeddings (all-MiniLM-L6-v2)
    try:
        from app.services.embedding_service import encode_texts

        q_onnx = encode_texts(queries)
        c_onnx = encode_texts(corpus)
        if q_onnx is not None and c_onnx is not None:
            sim = np.matmul(q_onnx, c_onnx.T)
            return np.clip(sim, 0.0, 1.0), "onnx_minilm_l6_v2+keyword"
    except Exception:
        pass

    model = _get_embedding_model()
    if model is not None:
        try:
            q_emb = model.encode(queries, normalize_embeddings=True)
            c_emb = model.encode(corpus, normalize_embeddings=True)
            sim = np.matmul(q_emb, c_emb.T)
            return np.clip(sim, 0.0, 1.0), "embeddings+keyword"
        except Exception:
            pass

    try:
        def _tfidf_tokenizer(text: str) -> list[str]:
            raw = re.findall(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)+|[a-zA-Z0-9]{2,}", text.lower())
            out: list[str] = []
            for tok in raw:
                if tok in STOPWORDS:
                    continue
                out.append(_stem_token(tok))
                if "-" in tok:
                    for part in tok.split("-"):
                        if len(part) >= 2 and part not in STOPWORDS:
                            out.append(_stem_token(part))
            return out

        vectorizer = TfidfVectorizer(
            tokenizer=_tfidf_tokenizer,
            token_pattern=None,
            ngram_range=(1, 2),
            min_df=1,
        )
        expanded_queries = [expand_academic_text(q) for q in queries]
        expanded_corpus = [expand_academic_text(c) for c in corpus]
        all_texts = expanded_queries + expanded_corpus
        matrix = vectorizer.fit_transform(all_texts)
        q_mat = matrix[: len(queries)]
        c_mat = matrix[len(queries) :]
        word_sim = cosine_similarity(q_mat, c_mat)

        # Lightweight character n-gram TF-IDF captures morphological variants offline
        char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=1,
            sublinear_tf=True,
        )
        char_mat = char_vec.fit_transform(all_texts)
        char_sim = cosine_similarity(char_mat[: len(queries)], char_mat[len(queries) :])

        sim = 0.75 * word_sim + 0.25 * char_sim
        return np.clip(sim, 0.0, 1.0), "tfidf+char_ngram+alias"
    except Exception:
        matrix = np.zeros((len(queries), len(corpus)))
        for i, q in enumerate(queries):
            for j, c in enumerate(corpus):
                matrix[i, j] = keyword_overlap_score(q, c)
        return matrix, "keyword"
