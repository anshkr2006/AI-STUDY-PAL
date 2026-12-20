"""Server-side Google Gen AI (Gemini) provider wrapper using the official google-genai SDK.

Free-tier safety rules:
- API keys are read strictly from server-side environment variables and never logged/returned.
- Model name is configurable via GEMINI_MODEL (defaults to free-tier Flash model).
- Token budgets, timeouts, and error classification protect against quota exhaustion.
"""

from __future__ import annotations

import logging
import os
import queue
import threading
import time
from dataclasses import dataclass
from typing import Iterator

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_SECONDS = 25
DEFAULT_FIRST_TOKEN_TIMEOUT_SECONDS = 12
DEFAULT_OVERALL_TIMEOUT_SECONDS = 60
DEFAULT_MAX_OUTPUT_TOKENS = 2400


@dataclass(frozen=True)
class GeminiErrorInfo:
    code: str
    message: str


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


def get_gemini_timeout_seconds() -> int:
    try:
        val = int(os.getenv("GEMINI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
        return max(5, min(val, 60))
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def get_first_token_timeout_seconds() -> float:
    try:
        val = float(os.getenv("GEMINI_FIRST_TOKEN_TIMEOUT_SECONDS", str(DEFAULT_FIRST_TOKEN_TIMEOUT_SECONDS)))
        return max(3.0, min(val, 45.0))
    except ValueError:
        return float(DEFAULT_FIRST_TOKEN_TIMEOUT_SECONDS)


def get_overall_timeout_seconds() -> float:
    try:
        val = float(os.getenv("GEMINI_OVERALL_TIMEOUT_SECONDS", str(DEFAULT_OVERALL_TIMEOUT_SECONDS)))
        return max(8.0, min(val, 120.0))
    except ValueError:
        return float(DEFAULT_OVERALL_TIMEOUT_SECONDS)


def get_gemini_max_output_tokens() -> int:
    try:
        val = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
        return max(128, min(val, 4096))
    except ValueError:
        return DEFAULT_MAX_OUTPUT_TOKENS


def is_gemini_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def get_gemini_config_status() -> dict[str, object]:
    """Return non-secret Gemini configuration metadata."""
    configured = is_gemini_configured()
    provider = os.getenv("AI_PROVIDER", "local").strip().lower()
    return {
        "configured_provider": provider,
        "gemini_available": configured,
        "gemini_model": get_gemini_model(),
        "max_output_tokens": get_gemini_max_output_tokens(),
        "timeout_seconds": get_gemini_timeout_seconds(),
        "local_fallback_ready": True,
    }


def classify_gemini_error(exc: Exception) -> GeminiErrorInfo:
    """Classify provider exceptions into safe user-facing messages (never exposing keys)."""
    text = str(exc).lower()
    exc_name = type(exc).__name__.lower()

    if "api_key_invalid" in text or "api key not valid" in text or "invalid api key" in text or "unauthenticated" in text or "401" in text:
        return GeminiErrorInfo("invalid_key", "Gemini API key is invalid or unauthorized. Showing local study-material fallback.")
    if "resource_exhausted" in text or "quota" in text or "billing" in text:
        return GeminiErrorInfo("quota_exhausted", "Gemini free-tier quota is exhausted for now. Showing local study-material fallback.")
    if "429" in text or "rate limit" in text or "too many requests" in text:
        return GeminiErrorInfo("rate_limited", "Gemini rate limit reached. Please retry shortly; showing local fallback.")
    if "not found" in text or "404" in text or "model" in text and "not supported" in text:
        return GeminiErrorInfo("model_unavailable", "Configured Gemini model is currently unavailable. Showing local study-material fallback.")
    if "timeout" in text or "deadline" in text or "timed out" in exc_name or "timeout" in exc_name:
        return GeminiErrorInfo("timeout", "Gemini request timed out. Showing local study-material fallback.")
    if "connection" in text or "network" in text or "dns" in text:
        return GeminiErrorInfo("network_error", "Network error reaching Gemini. Showing local study-material fallback.")
    return GeminiErrorInfo("provider_error", "Gemini is temporarily unavailable. Showing local study-material fallback.")


def _build_client():
    """Instantiate a google.genai.Client using server-side GEMINI_API_KEY."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    from google import genai
    from google.genai import types

    timeout_ms = get_gemini_timeout_seconds() * 1000
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )


def generate_text(
    *,
    system_instruction: str,
    prompt: str,
    model: str | None = None,
    max_output_tokens: int | None = None,
    temperature: float = 0.35,
) -> str:
    """Single non-streaming Gemini generation call via google-genai SDK."""
    from google.genai import types

    client = _build_client()
    target_model = model or get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens or get_gemini_max_output_tokens(),
    )
    response = client.models.generate_content(
        model=target_model,
        contents=prompt,
        config=config,
    )
    return (response.text or "").strip()


def stream_text(
    *,
    system_instruction: str,
    prompt: str,
    model: str | None = None,
    max_output_tokens: int | None = None,
    temperature: float = 0.35,
) -> Iterator[str]:
    """Stream text chunks from Gemini via google-genai SDK."""
    from google.genai import types

    client = _build_client()
    target_model = model or get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens or get_gemini_max_output_tokens(),
    )
    stream = client.models.generate_content_stream(
        model=target_model,
        contents=prompt,
        config=config,
    )
    for chunk in stream:
        text = getattr(chunk, "text", None)
        if text:
            yield text


def _extract_finish_reason(chunk: object) -> str | None:
    """Safely extract finish_reason name from a Gemini response chunk."""
    candidates = getattr(chunk, "candidates", None) or []
    if not candidates:
        return None
    reason = getattr(candidates[0], "finish_reason", None)
    if reason is None:
        return None
    name = getattr(reason, "name", None)
    return str(name or reason).upper()


def stream_text_with_timeouts(
    *,
    system_instruction: str,
    prompt: str,
    model: str | None = None,
    max_output_tokens: int | None = None,
    temperature: float = 0.35,
    first_token_timeout: float | None = None,
    overall_timeout: float | None = None,
    meta_out: dict[str, object] | None = None,
) -> Iterator[str]:
    """Stream Gemini text chunks with strict first-token and overall deadlines.

    Populates ``meta_out`` (if provided) with non-private diagnostic metadata:
    ``finish_reason``, ``chunks``, ``chars``, ``elapsed_ms``.
    """
    from google.genai import types

    ft_timeout = first_token_timeout if first_token_timeout is not None else get_first_token_timeout_seconds()
    total_timeout = overall_timeout if overall_timeout is not None else get_overall_timeout_seconds()
    t0 = time.monotonic()
    deadline = t0 + total_timeout

    q: queue.Queue[tuple[str, object]] = queue.Queue()
    stop_event = threading.Event()
    diag: dict[str, object] = {"finish_reason": None, "chunks": 0, "chars": 0}

    def _producer() -> None:
        try:
            client = _build_client()
            target_model = model or get_gemini_model()
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=temperature,
                max_output_tokens=max_output_tokens or get_gemini_max_output_tokens(),
            )
            stream = client.models.generate_content_stream(
                model=target_model,
                contents=prompt,
                config=config,
            )
            for chunk in stream:
                if stop_event.is_set():
                    break
                fr = _extract_finish_reason(chunk)
                if fr:
                    diag["finish_reason"] = fr
                text = getattr(chunk, "text", None)
                if text:
                    q.put(("chunk", text))
            q.put(("done", None))
        except Exception as exc:
            q.put(("error", exc))

    worker = threading.Thread(target=_producer, daemon=True)
    worker.start()

    got_first = False
    try:
        while True:
            remaining_total = deadline - time.monotonic()
            if remaining_total <= 0:
                raise TimeoutError("Overall request timeout exceeded while waiting for Gemini.")
            wait_s = min(ft_timeout, remaining_total) if not got_first else min(15.0, remaining_total)
            try:
                kind, payload = q.get(timeout=wait_s)
            except queue.Empty as exc:
                if not got_first:
                    raise TimeoutError("First response timeout exceeded while waiting for Gemini.") from exc
                raise TimeoutError("Stream stalled while waiting for Gemini.") from exc

            if kind == "chunk":
                got_first = True
                s = str(payload)
                diag["chunks"] = int(diag["chunks"]) + 1
                diag["chars"] = int(diag["chars"]) + len(s)
                yield s
            elif kind == "done":
                break
            elif kind == "error":
                raise payload  # type: ignore[misc]
    finally:
        stop_event.set()
        diag["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
        if meta_out is not None:
            meta_out.update(diag)
        logger.info(
            "gemini_stream model=%s finish_reason=%s chunks=%s chars=%s elapsed_ms=%s",
            model or get_gemini_model(),
            diag.get("finish_reason"),
            diag.get("chunks"),
            diag.get("chars"),
            diag.get("elapsed_ms"),
        )


def verify_connectivity() -> dict[str, object]:
    """Perform ONE minimal synthetic check containing zero personal/academic data."""
    model = get_gemini_model()
    if not is_gemini_configured():
        return {"ok": False, "model": model, "error_code": "missing_key", "message": "GEMINI_API_KEY not set."}
    try:
        text = generate_text(
            system_instruction="Respond concisely.",
            prompt="Reply with OK.",
            model=model,
            max_output_tokens=16,
            temperature=0.0,
        )
        return {"ok": bool(text), "model": model, "reply_preview": text[:20]}
    except Exception as exc:
        err = classify_gemini_error(exc)
        logger.warning("Gemini connectivity check failed (%s)", err.code)
        return {"ok": False, "model": model, "error_code": err.code, "message": err.message}
