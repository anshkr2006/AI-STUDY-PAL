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

UNIT_HEADER_RE = re.compile(
    r"^(?:unit|module|chapter|part|section)\s*[-–:]?\s*([ivxlcdm\d]+)?\s*[-–:.]?\s*(.*)$",
    re.IGNORECASE,
)


@dataclass
class TextChunk:
    """Represents a chunk of text from a specific document and page."""

    document_id: int
    document_title: str
    page_number: int
    text: str


def tokenize_keywords(text: str) -> set[str]:
    """Extract normalized meaningful keywords from text."""
    tokens = re.findall(r"[a-zA-Z0-9]{2,}", text.lower())
    return {t for t in tokens if t not in STOPWORDS}


def keyword_overlap_score(query: str, target: str) -> float:
    """Compute fraction of query keywords present in target text."""
    q_tokens = tokenize_keywords(query)
    if not q_tokens:
        return 0.0
    t_tokens = tokenize_keywords(target)
    if not t_tokens:
        return 0.0
    return len(q_tokens & t_tokens) / len(q_tokens)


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
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            min_df=1,
        )
        all_texts = queries + corpus
        matrix = vectorizer.fit_transform(all_texts)
        q_mat = matrix[: len(queries)]
        c_mat = matrix[len(queries) :]
        sim = cosine_similarity(q_mat, c_mat)
        return np.clip(sim, 0.0, 1.0), "tfidf+keyword"
    except Exception:
        matrix = np.zeros((len(queries), len(corpus)))
        for i, q in enumerate(queries):
            for j, c in enumerate(corpus):
                matrix[i, j] = keyword_overlap_score(q, c)
        return matrix, "keyword"


def extract_syllabus_units_and_topics(
    pages: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    """Extract structured units and topics from syllabus page texts."""
    units: list[dict[str, object]] = []
    current_unit = {"unit_name": "General Syllabus", "unit_order": 1, "topics": []}

    def add_topics_from_line(line_text: str) -> None:
        cleaned = re.sub(r"^[\s•●▪◦\-*\d.)]+", "", line_text).strip()
        if not cleaned or len(cleaned) < 3:
            return
        parts = re.split(r"[;•|]+|,\s+", cleaned)
        for part in parts:
            topic = re.sub(r"\s+", " ", part).strip(" .:-")
            if len(topic) >= 3 and len(topic) <= 180:
                if topic not in current_unit["topics"]:
                    current_unit["topics"].append(topic)

    for page in pages:
        text = str(page.get("text_content") or "")
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            match = UNIT_HEADER_RE.match(line)
            if match and (match.group(1) or ":" in line or len(line) < 90):
                if current_unit["topics"]:
                    units.append(current_unit)
                unit_num = match.group(1) or str(len(units) + 1)
                unit_title = (match.group(2) or "").strip(" -:")
                label = (
                    f"Unit {unit_num}: {unit_title}"
                    if unit_title
                    else f"Unit {unit_num}"
                )
                current_unit = {
                    "unit_name": label[:180],
                    "unit_order": len(units) + 1,
                    "topics": [],
                }
                continue

            add_topics_from_line(line)

    if current_unit["topics"]:
        units.append(current_unit)

    return units
