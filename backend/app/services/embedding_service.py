"""Lightweight offline ONNX neural embedding & RAG retrieval service.

Uses the official ``sentence-transformers/all-MiniLM-L6-v2`` ONNX weights
stored locally (git-ignored) under ``backend/instance/models/all-MiniLM-L6-v2``.
No PyTorch dependency and zero network calls during inference.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:
    import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_MODEL_DIR = (
    Path(__file__).resolve().parents[2] / "instance" / "models" / "all-MiniLM-L6-v2"
)
MAX_SEQ_LEN = 256
MAX_CACHE_SIZE = max(64, int(os.getenv("ONNX_CACHE_MAX_SIZE", "256")))
DEFAULT_BATCH_SIZE = max(1, int(os.getenv("ONNX_EMBEDDING_BATCH_SIZE", "8")))


def _resolve_model_path(model_dir: Path) -> Path:
    """Resolve ONNX model path, supporting explicit filename or quantized fallback."""
    explicit = os.getenv("ONNX_MODEL_FILENAME", "").strip()
    if explicit:
        return model_dir / "onnx" / explicit
    default_path = model_dir / "onnx" / "model.onnx"
    if default_path.is_file():
        return default_path
    quant_path = model_dir / "onnx" / "model_quint8_avx2.onnx"
    return quant_path if quant_path.is_file() else default_path


class _OnnxMiniLMEmbedder:
    """Lazy-loaded ONNX Runtime CPU embedder for all-MiniLM-L6-v2."""

    def __init__(self, model_dir: Path) -> None:
        self.model_dir = model_dir
        self._model_path = _resolve_model_path(model_dir)
        self._tokenizer_path = model_dir / "tokenizer.json"
        self._session = None
        self._tokenizer = None
        self._input_names: set[str] = set()
        self._load_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self.load_time_ms: float | None = None
        self.load_error: str | None = None
        self.available: bool = self._model_path.is_file() and self._tokenizer_path.is_file()

    def _ensure_loaded(self) -> bool:
        if self._session is not None and self._tokenizer is not None:
            return True
        if not self.available:
            return False
        with self._load_lock:
            if self._session is not None and self._tokenizer is not None:
                return True
            t0 = time.perf_counter()
            try:
                os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
                import onnxruntime as ort
                import tokenizers as tk

                ort.set_default_logger_severity(3)

                raw_tok = tk.Tokenizer.from_file(str(self._tokenizer_path))
                if hasattr(raw_tok, "enable_truncation"):
                    # tokenizers < 1.0 API
                    raw_tok.enable_truncation(max_length=MAX_SEQ_LEN)
                    raw_tok.enable_padding(pad_id=0, pad_token="[PAD]")
                    tok = raw_tok
                else:
                    # tokenizers >= 1.0 API
                    raw_tok.truncation = tk.Truncation(max_length=MAX_SEQ_LEN)
                    raw_tok.padding = tk.Padding(pad_id=0, pad_token="[PAD]")
                    tok = raw_tok.compile()

                sess_opts = ort.SessionOptions()
                sess_opts.intra_op_num_threads = max(1, int(os.getenv("ONNX_INTRA_OP_THREADS", "1")))
                sess_opts.inter_op_num_threads = max(1, int(os.getenv("ONNX_INTER_OP_THREADS", "1")))
                sess_opts.enable_cpu_mem_arena = os.getenv("ONNX_CPU_MEM_ARENA", "false").lower() == "true"
                sess_opts.enable_mem_pattern = False
                opt_level = os.getenv("ONNX_GRAPH_OPT_LEVEL", "basic").strip().lower()
                opt_map = {
                    "disable": ort.GraphOptimizationLevel.ORT_DISABLE_ALL,
                    "basic": ort.GraphOptimizationLevel.ORT_ENABLE_BASIC,
                    "extended": ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED,
                    "all": ort.GraphOptimizationLevel.ORT_ENABLE_ALL,
                }
                if opt_level in opt_map:
                    sess_opts.graph_optimization_level = opt_map[opt_level]
                try:
                    sess_opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
                except Exception:
                    pass

                sess = ort.InferenceSession(
                    str(self._model_path),
                    sess_options=sess_opts,
                    providers=["CPUExecutionProvider"],
                )
                self._input_names = {inp.name for inp in sess.get_inputs()}
                self._tokenizer = tok
                self._session = sess
                self.load_error = None
                self.load_time_ms = round((time.perf_counter() - t0) * 1000, 2)
                return True
            except Exception as exc:
                self.load_error = f"{type(exc).__name__}: {exc}"
                logger.warning("Failed to load ONNX embedding model from %s: %s", self.model_dir, self.load_error)
                self.available = False
                return False

    def encode(self, texts: Sequence[str], batch_size: int | None = None) -> np.ndarray | None:
        """Encode texts to L2-normalized float32 embeddings of shape (N, 384)."""
        import numpy as np

        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        if not self._ensure_loaded():
            return None
        effective_batch_size = max(1, batch_size if batch_size is not None else DEFAULT_BATCH_SIZE)

        results: list[np.ndarray | None] = [None] * len(texts)
        missing_idxs: list[int] = []
        missing_texts: list[str] = []

        with self._cache_lock:
            for i, txt in enumerate(texts):
                key = hashlib.sha256(txt.encode("utf-8", errors="ignore")).hexdigest()
                cached = self._cache.get(key)
                if cached is not None:
                    self._cache.move_to_end(key)
                    results[i] = cached
                else:
                    missing_idxs.append(i)
                    missing_texts.append(txt)

        if missing_texts:
            assert self._session is not None and self._tokenizer is not None
            for start in range(0, len(missing_texts), effective_batch_size):
                batch = missing_texts[start : start + effective_batch_size]
                batch_idxs = missing_idxs[start : start + effective_batch_size]
                encodings = self._tokenizer.encode_batch(batch)
                input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
                attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)

                feed: dict[str, np.ndarray] = {
                    "input_ids": input_ids,
                    "attention_mask": attention_mask,
                }
                if "token_type_ids" in self._input_names:
                    feed["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

                outputs = self._session.run(None, feed)
                token_emb = outputs[0]  # (B, L, 384)
                mask_exp = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
                summed = np.sum(token_emb * mask_exp, axis=1)
                denom = np.clip(np.sum(mask_exp, axis=1), a_min=1e-9, a_max=None)
                pooled = summed / denom
                norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-9, a_max=None)
                normalized = (pooled / norms).astype(np.float32)

                with self._cache_lock:
                    for j, out_idx in enumerate(batch_idxs):
                        vec = normalized[j]
                        results[out_idx] = vec
                        key = hashlib.sha256(texts[out_idx].encode("utf-8", errors="ignore")).hexdigest()
                        self._cache[key] = vec
                        self._cache.move_to_end(key)
                        while len(self._cache) > MAX_CACHE_SIZE:
                            self._cache.popitem(last=False)

        return np.vstack([r for r in results if r is not None]).astype(np.float32)


_EMBEDDER_INSTANCE: _OnnxMiniLMEmbedder | None = None
_EMBEDDER_LOCK = threading.Lock()


def get_model_dir() -> Path:
    custom = os.getenv("EMBEDDING_MODEL_DIR", "").strip()
    return Path(custom) if custom else DEFAULT_MODEL_DIR


def _is_enabled() -> bool:
    return os.getenv("ENABLE_LOCAL_EMBEDDINGS", "true").lower() == "true"


def get_onnx_embedder() -> _OnnxMiniLMEmbedder | None:
    """Return the lazy ONNX MiniLM embedder if enabled and model files exist locally."""
    global _EMBEDDER_INSTANCE
    if not _is_enabled():
        return None
    model_dir = get_model_dir()
    with _EMBEDDER_LOCK:
        if _EMBEDDER_INSTANCE is None or _EMBEDDER_INSTANCE.model_dir != model_dir:
            _EMBEDDER_INSTANCE = _OnnxMiniLMEmbedder(model_dir)
    if not _EMBEDDER_INSTANCE.available:
        return None
    return _EMBEDDER_INSTANCE


def encode_texts(texts: Sequence[str], batch_size: int | None = None) -> np.ndarray | None:
    """Public helper returning L2-normalized neural embeddings or None when unavailable."""
    embedder = get_onnx_embedder()
    if embedder is None:
        return None
    return embedder.encode(texts, batch_size=batch_size)


def retrieve_relevant_chunks(
    query: str,
    chunks: Sequence[dict[str, object]],
    top_k: int = 5,
    min_score: float = 0.20,
    allowed_user_id: int | None = None,
    allowed_subject_ids: set[int] | None = None,
) -> list[dict[str, object]]:
    """Reusable RAG retrieval helper preserving user, subject, and page isolation."""
    import numpy as np
    filtered: list[dict[str, object]] = []
    for ch in chunks:
        if allowed_user_id is not None and ch.get("user_id") is not None:
            if int(ch["user_id"]) != allowed_user_id:
                continue
        if allowed_subject_ids is not None and ch.get("subject_id") is not None:
            if int(ch["subject_id"]) not in allowed_subject_ids:
                continue
        filtered.append(ch)
    if not filtered or not query.strip():
        return []

    texts = [str(ch.get("text_content") or ch.get("text") or "") for ch in filtered]
    q_emb = encode_texts([query])
    c_emb = encode_texts(texts)
    if q_emb is None or c_emb is None:
        return []

    sims = np.clip(np.matmul(q_emb, c_emb.T)[0], 0.0, 1.0)
    ranked = sorted(
        [(float(sims[i]), i) for i in range(len(filtered)) if float(sims[i]) >= min_score],
        key=lambda x: x[0],
        reverse=True,
    )[:top_k]
    return [
        {
            **filtered[i],
            "similarity_score": round(score, 4),
            "backend": "onnx_minilm_l6_v2",
        }
        for score, i in ranked
    ]


def get_embedding_runtime_info() -> dict[str, object]:
    """Return active embedding backend metadata and cache statistics."""
    embedder = get_onnx_embedder()
    model_dir = get_model_dir()
    model_file = _resolve_model_path(model_dir)
    return {
        "model_id": "sentence-transformers/all-MiniLM-L6-v2",
        "backend": "onnx_cpu" if embedder is not None else "fallback_tfidf_char_ngram_alias",
        "enabled": _is_enabled(),
        "model_present_locally": model_file.is_file(),
        "model_size_mb": round(model_file.stat().st_size / (1024 * 1024), 2) if model_file.is_file() else 0.0,
        "load_time_ms": embedder.load_time_ms if embedder is not None else None,
        "load_error": embedder.load_error if embedder is not None else None,
        "cache_entries": len(embedder._cache) if embedder is not None else 0,
    }
