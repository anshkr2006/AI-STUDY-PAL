"""AI Academic Mentor orchestration: daily quotas, project budget, streaming, and local fallback."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Iterator, Sequence

from app.services import gemini_provider
from app.services.ai_quota import (
    DEFAULT_DAILY_GLOBAL_LIMIT,
    DEFAULT_DAILY_USER_LIMIT,
    get_daily_global_limit,
    get_daily_user_limit,
    get_quota_status,
    record_usage,
)
from app.services.mentor_context import build_mentor_context, format_history_for_prompt

DEFAULT_DAILY_USER_LIMIT = 50
DEFAULT_DAILY_GLOBAL_LIMIT = 450
DEFAULT_MAX_HISTORY_MESSAGES = 8
DEFAULT_MAX_INPUT_CHARS = 12000


def deduplicate_continuation(existing: str, continuation: str) -> str:
    """Append continuation text while trimming any overlapping suffix/prefix."""
    if not existing:
        return continuation.lstrip()
    if not continuation:
        return existing
    tail = existing[-240:]
    max_overlap = min(len(tail), len(continuation))
    for size in range(max_overlap, 15, -1):
        if tail.endswith(continuation[:size]):
            return existing + continuation[size:]
    if existing.endswith((" ", "\n")) or continuation.startswith((" ", "\n")):
        return existing + continuation
    return existing + "\n" + continuation


def get_daily_user_limit() -> int:
    try:
        return max(1, int(os.getenv("MENTOR_DAILY_USER_LIMIT", str(DEFAULT_DAILY_USER_LIMIT))))
    except ValueError:
        return DEFAULT_DAILY_USER_LIMIT


def get_daily_global_limit() -> int:
    try:
        return max(1, int(os.getenv("MENTOR_DAILY_GLOBAL_LIMIT", str(DEFAULT_DAILY_GLOBAL_LIMIT))))
    except ValueError:
        return DEFAULT_DAILY_GLOBAL_LIMIT


def get_max_input_chars() -> int:
    try:
        return max(2000, min(int(os.getenv("MENTOR_MAX_INPUT_CHARS", str(DEFAULT_MAX_INPUT_CHARS))), 24000))
    except ValueError:
        return DEFAULT_MAX_INPUT_CHARS


def _utc_today() -> date:
    return datetime.now(timezone.utc).date()


def _next_utc_reset_iso() -> str:
    tomorrow = _utc_today() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=timezone.utc).isoformat()


def get_quota_status(user_id: int) -> dict[str, object]:
    today = _utc_today()
    user_row = MentorUsage.query.filter_by(scope="user", user_id=user_id, usage_date=today).first()
    global_row = MentorUsage.query.filter_by(scope="global", user_id=None, usage_date=today).first()

    daily_limit = get_daily_user_limit()
    global_limit = get_daily_global_limit()
    used_today = int(user_row.request_count) if user_row else 0
    global_used = int(global_row.request_count) if global_row else 0

    return {
        "daily_limit": daily_limit,
        "used_today": used_today,
        "remaining_today": max(0, daily_limit - used_today),
        "global_limit": global_limit,
        "global_used_today": global_used,
        "global_remaining_today": max(0, global_limit - global_used),
        "reset_at_utc": _next_utc_reset_iso(),
    }


def record_usage(user_id: int, input_tokens_est: int = 0, output_tokens_est: int = 0) -> None:
    """Increment both per-user and project-wide daily AI Mentor request counters."""
    today = _utc_today()
    for scope, uid in (("user", user_id), ("global", None)):
        row = MentorUsage.query.filter_by(scope=scope, user_id=uid, usage_date=today).first()
        if row is None:
            row = MentorUsage(
                scope=scope,
                user_id=uid,
                usage_date=today,
                request_count=0,
                input_tokens_est=0,
                output_tokens_est=0,
            )
            db.session.add(row)
        row.request_count = int(row.request_count or 0) + 1
        row.input_tokens_est = int(row.input_tokens_est or 0) + max(0, int(input_tokens_est))
        row.output_tokens_est = int(row.output_tokens_est or 0) + max(0, int(output_tokens_est))
    db.session.commit()


def build_local_extractive_answer(
    query: str,
    context_bundle: dict[str, object],
    reason: str | None = None,
) -> str:
    """Construct a transparent, structured offline fallback grounded strictly in local DB/PDF data."""
    q_low = (query or "").lower()
    citations: list[dict[str, object]] = context_bundle.get("citations") or []  # type: ignore[assignment]
    structured: dict[str, object] = context_bundle.get("structured") or {}  # type: ignore[assignment]

    lines: list[str] = ["> **Local Fallback (Offline)** — External AI was not used."]
    if reason:
        lines.append(f"> {reason}")
    lines.append("")

    missing_topics = structured.get("missing_topics") or []
    pyq_items = structured.get("pyq_items") or []
    weak_concepts = structured.get("weak_concepts") or []
    plan_tasks = structured.get("plan_tasks") or []
    subjects = structured.get("subjects") or []
    quiz_summary = structured.get("quiz_summary") or {}

    syllabus_metrics = structured.get("syllabus_metrics") or []
    pyq_metrics = structured.get("pyq_metrics") or []
    if syllabus_metrics or pyq_metrics:
        lines.append("### Verified Analytics Snapshot")
        for sm in syllabus_metrics:
            lines.append(
                f"- **{sm['subject']}**: Weighted coverage **{sm['overall_coverage_pct']}%** "
                f"({sm['covered_count']} covered, {sm['partial_count']} partial, "
                f"{sm['missing_count']} missing / {sm['total_topics']} total)"
            )
        for pm in pyq_metrics:
            lines.append(
                f"- **{pm['subject']} PYQs**: {pm['total_questions']} questions analyzed, "
                f"{pm['repeated_groups_count']} repeated-question clusters"
            )
        lines.append("")

    if any(k in q_low for k in ("missing", "gap", "syllabus", "chhut", "baaki")):
        if missing_topics:
            lines.append("### Missing / Partial Syllabus Topics")
            for t in missing_topics[:8]:
                lines.append(f"- **{t['topic']}** ({t['subject'] or 'Subject'}) — `{t['status']}`")
            lines.append("")
        else:
            lines.append("No missing syllabus topics were found in your latest syllabus analyses.")
            lines.append("")

    if any(k in q_low for k in ("pyq", "repeat", "past paper", "previous year")):
        if pyq_items:
            lines.append("### Repeated / Frequent PYQs")
            for p in pyq_items[:6]:
                lines.append(f"- **(Freq {p['frequency']})** {p['question']}")
            lines.append("")

    if any(k in q_low for k in ("weak", "struggl", "quiz", "score", "accuracy", "test")):
        if weak_concepts or quiz_summary.get("attempts"):
            lines.append("### Quiz & Weak Concept Summary")
            if quiz_summary.get("attempts"):
                lines.append(
                    f"- Completed quizzes: **{quiz_summary['attempts']}**, avg accuracy: **{quiz_summary.get('avg_accuracy_pct')}%**"
                )
            for w in weak_concepts[:6]:
                lines.append(f"- **{w['topic']}** — {w['wrong_responses']} incorrect responses")
            lines.append("")

    if any(k in q_low for k in ("exam", "study today", "kal", "padhu", "plan", "revision", "hour")):
        if subjects:
            lines.append("### Upcoming Exams")
            for s in subjects[:5]:
                date_str = s["exam_date"] or "not set"
                days = f" ({s['days_until_exam']} days left)" if s["days_until_exam"] is not None else ""
                lines.append(f"- **{s['name']}**: {date_str}{days}")
            lines.append("")
        if plan_tasks:
            lines.append("### Pending Study Tasks")
            for t in plan_tasks[:5]:
                lines.append(
                    f"- {t['topic']} — {t['duration_minutes']} min (`{t['task_type']}`, {t['scheduled_date'] or 'unscheduled'})"
                )
            lines.append("")

    if citations:
        lines.append("### Relevant Excerpts From Your Notes")
        for c in citations[:4]:
            lines.append(f"- **[{c['document_title']}, p. {c['page_number']}]**: {c['excerpt']}")
    else:
        lines.append("No matching excerpts were found in your uploaded notes for this query.")

    lines.append("")
    lines.append(
        "_To get a full personalized explanation from Gemini, enable External AI Consent in Settings and ensure quota is available._"
    )
    return "\n".join(lines)


def stream_mentor_reply(
    *,
    user_id: int,
    query: str,
    subject_id: int | None,
    history_messages: Sequence[object],
    language_preference: str,
    use_external_ai: bool,
    external_consent: bool,
    user_saved_consent: bool,
) -> Iterator[dict[str, object]]:
    """Yield SSE-ready event dicts: meta, token, done."""
    context_bundle = build_mentor_context(
        user_id=user_id,
        query=query,
        subject_id=subject_id,
        language_preference=language_preference,
    )
    citations = context_bundle["citations"]
    context_disclosure = context_bundle["context_disclosure"]
    quota = get_quota_status(user_id)

    yield {
        "event": "meta",
        "data": {
            "citations": citations,
            "context_disclosure": context_disclosure,
            "quota": quota,
        },
    }

    # Determine whether we may call Gemini
    fallback_reason: str | None = None
    if not use_external_ai:
        fallback_reason = "Local mode selected."
    elif not (external_consent and user_saved_consent):
        fallback_reason = "External AI consent is not enabled for this request."
    elif not gemini_provider.is_gemini_configured():
        fallback_reason = "Gemini API key is not configured on the server."
    elif quota["remaining_today"] <= 0:
        fallback_reason = f"Daily personal limit reached ({quota['daily_limit']} messages/day). Resets at {quota['reset_at_utc']}."
    elif quota["global_remaining_today"] <= 0:
        fallback_reason = "Project-wide daily free-tier request budget reached. Please try again tomorrow."

    if fallback_reason is not None:
        text = build_local_extractive_answer(query, context_bundle, reason=fallback_reason)
        yield {"event": "token", "data": {"delta": text}}
        yield {
            "event": "done",
            "data": {
                "content": text,
                "status": "completed",
                "provider_used": "local_extractive",
                "model_name": None,
                "ai_generated": False,
                "error_code": None,
                "error_message": None,
                "input_tokens_est": context_bundle["input_tokens_est"],
                "output_tokens_est": max(1, len(text) // 4),
                "quota": quota,
            },
        }
        return

    # Construct bounded prompt for Gemini
    history_text = format_history_for_prompt(history_messages, max_messages=DEFAULT_MAX_HISTORY_MESSAGES)
    max_chars = get_max_input_chars()
    context_text = str(context_bundle["context_text"])
    if len(context_text) > max_chars - 1500:
        context_text = context_text[: max_chars - 1500] + "\n...(truncated to protect free-tier token budget)"

    prompt_parts = [context_text]
    if history_text:
        prompt_parts.append(history_text)
    prompt_parts.append(f"## Current Student Question\n{query}")
    full_prompt = "\n\n".join(prompt_parts)
    in_tokens = max(1, (len(str(context_bundle["system_instruction"])) + len(full_prompt)) // 4)
    model_name = gemini_provider.get_gemini_model()

    accumulated: list[str] = []
    stream_meta: dict[str, object] = {}
    try:
        yield {"event": "status", "data": {"stage": "generating"}}
        for chunk in gemini_provider.stream_text_with_timeouts(
            system_instruction=str(context_bundle["system_instruction"]),
            prompt=full_prompt,
            model=model_name,
            meta_out=stream_meta,
        ):
            accumulated.append(chunk)
            yield {"event": "token", "data": {"delta": chunk}}

        full_text = "".join(accumulated).strip()
        if not full_text:
            raise RuntimeError("Empty response from Gemini.")

        finish_reason = str(stream_meta.get("finish_reason") or "").upper()
        is_truncated = finish_reason == "MAX_TOKENS"
        out_tokens = max(1, len(full_text) // 4)
        record_usage(user_id, in_tokens, out_tokens)
        updated_quota = get_quota_status(user_id)
        yield {
            "event": "done",
            "data": {
                "content": full_text,
                "status": "completed",
                "provider_used": "gemini",
                "model_name": model_name,
                "ai_generated": True,
                "error_code": "truncated" if is_truncated else None,
                "error_message": (
                    "Response reached the output limit. Click Continue Generating to finish it."
                    if is_truncated
                    else None
                ),
                "finish_reason": finish_reason or None,
                "truncated": is_truncated,
                "input_tokens_est": in_tokens,
                "output_tokens_est": out_tokens,
                "quota": updated_quota,
            },
        }
    except Exception as exc:
        err = gemini_provider.classify_gemini_error(exc)
        # If partial text already streamed, mark stopped/failed without losing it
        if accumulated:
            partial = "".join(accumulated).strip()
            record_usage(user_id, in_tokens, max(1, len(partial) // 4))
            yield {
                "event": "done",
                "data": {
                    "content": partial,
                    "status": "failed",
                    "provider_used": "gemini",
                    "model_name": model_name,
                    "ai_generated": True,
                    "error_code": err.code,
                    "error_message": err.message,
                    "input_tokens_est": in_tokens,
                    "output_tokens_est": max(1, len(partial) // 4),
                    "quota": get_quota_status(user_id),
                },
            }
            return

        fallback_text = build_local_extractive_answer(query, context_bundle, reason=err.message)
        yield {"event": "token", "data": {"delta": fallback_text}}
        yield {
            "event": "done",
            "data": {
                "content": fallback_text,
                "status": "completed",
                "provider_used": "local_extractive",
                "model_name": model_name,
                "ai_generated": False,
                "error_code": err.code,
                "error_message": err.message,
                "input_tokens_est": 0,
                "output_tokens_est": max(1, len(fallback_text) // 4),
                "quota": get_quota_status(user_id),
            },
        }
