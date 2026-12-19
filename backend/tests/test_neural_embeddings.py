"""Tests for local ONNX neural embeddings, RAG retrieval isolation, and offline fallback."""

from __future__ import annotations

import numpy as np
import pytest

from app.services import embedding_service as es
from app.services.nlp_service import compute_similarity_matrix


def _has_local_onnx_model() -> bool:
    model_file = es.DEFAULT_MODEL_DIR / "onnx" / "model.onnx"
    tok_file = es.DEFAULT_MODEL_DIR / "tokenizer.json"
    return model_file.is_file() and tok_file.is_file()


def test_offline_fallback_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_LOCAL_EMBEDDINGS", "false")
    assert es.encode_texts(["DRAM refresh"]) is None
    info = es.get_embedding_runtime_info()
    assert info["backend"] == "fallback_tfidf_char_ngram_alias"
    mat, method = compute_similarity_matrix(["DRAM refresh"], ["capacitor charge leaks"])
    assert method == "tfidf+char_ngram+alias"
    assert mat.shape == (1, 1)


def test_offline_fallback_when_model_dir_missing(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setenv("ENABLE_LOCAL_EMBEDDINGS", "true")
    monkeypatch.setenv("EMBEDDING_MODEL_DIR", str(tmp_path / "does-not-exist"))
    assert es.encode_texts(["Gray code"]) is None
    info = es.get_embedding_runtime_info()
    assert info["backend"] == "fallback_tfidf_char_ngram_alias"
    assert info["model_present_locally"] is False


@pytest.mark.skipif(not _has_local_onnx_model(), reason="Local ONNX MiniLM weights not downloaded")
def test_onnx_cpu_embedding_shape_and_semantics(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_LOCAL_EMBEDDINGS", "true")
    monkeypatch.delenv("EMBEDDING_MODEL_DIR", raising=False)
    texts = [
        "Stored charge leaks away so DRAM must be refreshed periodically.",
        "Dynamic RAM loses data over time because capacitor charge dissipates.",
        "Photosynthesis converts sunlight into chemical energy in plants.",
    ]
    emb = es.encode_texts(texts)
    assert emb is not None
    assert emb.shape == (3, 384)
    # Embeddings must be L2-normalized
    norms = np.linalg.norm(emb, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-4)

    sim_paraphrase = float(np.dot(emb[0], emb[1]))
    sim_unrelated = float(np.dot(emb[0], emb[2]))
    assert sim_paraphrase > sim_unrelated + 0.30

    info = es.get_embedding_runtime_info()
    assert info["backend"] == "onnx_cpu"
    assert info["cache_entries"] >= 3

    mat, method = compute_similarity_matrix([texts[0]], [texts[1]])
    assert method == "onnx_minilm_l6_v2+keyword"
    assert mat.shape == (1, 1)
    assert float(mat[0, 0]) > 0.40


@pytest.mark.skipif(not _has_local_onnx_model(), reason="Local ONNX MiniLM weights not downloaded")
def test_retrieve_relevant_chunks_enforces_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_LOCAL_EMBEDDINGS", "true")
    monkeypatch.delenv("EMBEDDING_MODEL_DIR", raising=False)
    chunks = [
        {
            "user_id": 1,
            "subject_id": 10,
            "page_number": 3,
            "text_content": "DRAM stores bits in capacitors that leak charge and require periodic refresh.",
        },
        {
            "user_id": 2,
            "subject_id": 10,
            "page_number": 1,
            "text_content": "DRAM stores bits in capacitors and must be refreshed regularly.",
        },
        {
            "user_id": 1,
            "subject_id": 20,
            "page_number": 5,
            "text_content": "DRAM refresh cycles prevent data loss from capacitor leakage.",
        },
    ]
    results = es.retrieve_relevant_chunks(
        "Why does dynamic RAM need refresh cycles?",
        chunks,
        top_k=5,
        min_score=0.20,
        allowed_user_id=1,
        allowed_subject_ids={10},
    )
    assert len(results) == 1
    assert results[0]["user_id"] == 1
    assert results[0]["subject_id"] == 10
    assert results[0]["page_number"] == 3
    assert results[0]["backend"] == "onnx_minilm_l6_v2"
