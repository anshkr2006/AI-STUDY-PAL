"""Domain service for the Intelligent Mistake Notebook (Phase 8B).

Centralizes:
- Question fingerprinting (preserves negation, digits, operators, math symbols).
- Idempotent mistake extraction from submitted QuizAttempts.
- Server-controlled Retry sessions with shuffled options (never leaking answers).
- Lifecycle state machine: unresolved -> improving -> resolved (2 consecutive correct retries).
- Duplicate-safe Mistake -> Smart Revision (SM-2) flashcard conversion.
- Explicit, dry-run-by-default historical backfill helper.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import random
import re
from typing import Sequence

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession
from app.models.quiz import QuizAttempt
from app.models.revision import RevisionCard
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic

STATUS_UNRESOLVED = "unresolved"
STATUS_IMPROVING = "improving"
STATUS_RESOLVED = "resolved"
CONSECUTIVE_CORRECT_TO_RESOLVE = 2
MAX_BATCH_RETRY_LIMIT = 25


class RetryAlreadySubmittedError(Exception):
    """Raised when a retry session has already been graded/submitted."""

_WS_RE = re.compile(r"\s+")
_HARMLESS_EDGE_PUNCT_RE = re.compile(r"^[.,;:!?\s]+|[.,;:!?\s]+$")


def _normalize_for_fingerprint(text: str) -> str:
    """Normalize whitespace, casing, and outer punctuation while preserving academic meaning.

    Explicitly PRESERVES:
    - negation words ('not', 'never', 'without', 'no', "doesn't")
    - digits and numbers ('0', '3', '8085', '2.5')
    - mathematical operators & symbols ('+', '-', '*', '/', '=', '<', '>', '^', '%')
    """
    s = (text or "").lower().strip()
    s = _WS_RE.sub(" ", s)
    s = _HARMLESS_EDGE_PUNCT_RE.sub("", s)
    return s


def compute_question_fingerprint(
    *,
    subject_id: int,
    canonical_topic: str,
    question_text: str,
    correct_answer_text: str,
) -> str:
    """Return a stable SHA-256 hex fingerprint independent of option ordering."""
    payload = "|".join(
        [
            str(subject_id),
            _normalize_for_fingerprint(canonical_topic),
            _normalize_for_fingerprint(question_text),
            _normalize_for_fingerprint(correct_answer_text),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _resolve_canonical_topic(user_id: int, subject_id: int, raw_topic: str) -> str:
    """Resolve raw topic to latest syllabus canonical topic name when a confident match exists."""
    cleaned = (raw_topic or "").strip()
    if not cleaned:
        return "General"
    try:
        from app.services.topic_matcher import score_topic_similarity

        latest = (
            SyllabusAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
            .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
            .first()
        )
        if not latest:
            return cleaned
        best_name = cleaned
        best_score = 0.0
        for t in SyllabusTopic.query.filter_by(analysis_id=latest.id).all():
            sc = score_topic_similarity(cleaned, t.topic_name)
            if sc > best_score:
                best_score = sc
                best_name = t.topic_name
        return best_name if best_score >= 0.72 else cleaned
    except Exception:
        return cleaned


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def record_quiz_attempt_mistakes(
    attempt: QuizAttempt,
    *,
    occurrence_kind: str | None = None,
) -> dict[str, int]:
    """Extract incorrect and skipped responses from a submitted QuizAttempt idempotently.

    Must be called inside an active DB transaction on an already-graded, submitted attempt.
    Returns counts: {new_mistakes, updated_mistakes, skipped_count, total_mistakes_saved}.
    """
    summary = {
        "new_mistakes": 0,
        "updated_mistakes": 0,
        "skipped_count": 0,
        "total_mistakes_saved": 0,
    }
    if attempt is None or attempt.status != "submitted":
        return summary

    now = attempt.submitted_at or _now_utc()
    canonical_topic = _resolve_canonical_topic(
        attempt.user_id, attempt.subject_id, attempt.topic_name
    )

    for resp in attempt.responses:
        # Never record correct answers as mistakes
        if resp.is_correct is True:
            continue
        q = resp.question
        if q is None:
            continue
        options = list(q.options or [])
        if not (0 <= q.correct_index < len(options)):
            continue

        is_skipped = resp.selected_index is None
        occ_type = occurrence_kind or ("quiz_skipped" if is_skipped else "quiz_incorrect")
        selected_text = (
            str(options[resp.selected_index])
            if (resp.selected_index is not None and 0 <= resp.selected_index < len(options))
            else None
        )
        correct_text = str(options[q.correct_index])
        fp = compute_question_fingerprint(
            subject_id=attempt.subject_id,
            canonical_topic=canonical_topic,
            question_text=q.question_text,
            correct_answer_text=correct_text,
        )

        record = (
            MistakeRecord.query.filter_by(
                user_id=attempt.user_id,
                subject_id=attempt.subject_id,
                fingerprint=fp,
            )
            .populate_existing()
            .with_for_update()
            .first()
        )

        is_new_record = False
        if record is None:
            try:
                with db.session.begin_nested():
                    record = MistakeRecord(
                        user_id=attempt.user_id,
                        subject_id=attempt.subject_id,
                        canonical_topic=canonical_topic,
                        fingerprint=fp,
                        original_question_id=q.id,
                        question_text=q.question_text,
                        options=options,
                        correct_index=q.correct_index,
                        correct_answer_text=correct_text,
                        explanation=q.explanation or "",
                        source_reference=q.source_reference,
                        last_selected_index=resp.selected_index,
                        last_selected_text=selected_text,
                        mistake_count=1,
                        retry_count=0,
                        successful_retry_count=0,
                        consecutive_correct_retries=0,
                        status=STATUS_UNRESOLVED,
                        first_incorrect_at=now,
                        last_incorrect_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                    db.session.add(record)
                    db.session.flush()
                    is_new_record = True
            except IntegrityError:
                record = (
                    MistakeRecord.query.filter_by(
                        user_id=attempt.user_id,
                        subject_id=attempt.subject_id,
                        fingerprint=fp,
                    )
                    .populate_existing()
                    .with_for_update()
                    .first()
                )
                if record is None:
                    raise
                is_new_record = False

        # Idempotency guard per (mistake_id, quiz_attempt_id, occurrence_type)
        existing_occ = MistakeOccurrence.query.filter_by(
            mistake_id=record.id,
            quiz_attempt_id=attempt.id,
            occurrence_type=occ_type,
        ).first()
        if existing_occ is not None:
            continue

        try:
            with db.session.begin_nested():
                db.session.add(
                    MistakeOccurrence(
                        mistake_id=record.id,
                        user_id=attempt.user_id,
                        quiz_attempt_id=attempt.id,
                        quiz_question_id=q.id,
                        selected_index=resp.selected_index,
                        selected_text=selected_text,
                        is_correct=False,
                        occurrence_type=occ_type,
                        created_at=now,
                    )
                )
                db.session.flush()
        except IntegrityError:
            continue

        if is_new_record:
            summary["new_mistakes"] += 1
        else:
            record.mistake_count += 1
            record.last_selected_index = resp.selected_index
            record.last_selected_text = selected_text
            record.last_incorrect_at = now
            record.status = STATUS_UNRESOLVED
            record.consecutive_correct_retries = 0
            record.resolved_at = None
            record.updated_at = now
            summary["updated_mistakes"] += 1

        if is_skipped:
            summary["skipped_count"] += 1
        summary["total_mistakes_saved"] += 1

    db.session.flush()
    return summary


def start_retry_session(mistake: MistakeRecord) -> MistakeRetrySession:
    """Create a server-controlled retry session with shuffled options."""
    options = list(mistake.options or [])
    indexed = [{"original_index": idx, "text": str(txt)} for idx, txt in enumerate(options)]
    rng = random.SystemRandom()
    rng.shuffle(indexed)
    shuffled = [
        {"slot": slot, "original_index": item["original_index"], "text": item["text"]}
        for slot, item in enumerate(indexed)
    ]
    session = MistakeRetrySession(
        user_id=mistake.user_id,
        mistake_id=mistake.id,
        shuffled_options=shuffled,
        status="active",
        created_at=_now_utc(),
    )
    db.session.add(session)
    db.session.flush()
    return session


def start_batch_retry_sessions(
    user_id: int,
    *,
    subject_id: int | None = None,
    topic: str | None = None,
    status: str | None = None,
    repeated_only: bool = False,
    limit: int = 10,
) -> list[MistakeRetrySession]:
    """Create server-controlled retry sessions for a filtered batch of mistakes."""
    bounded_limit = max(1, min(MAX_BATCH_RETRY_LIMIT, int(limit or 10)))
    query = MistakeRecord.query.filter_by(user_id=user_id)

    if subject_id is not None:
        query = query.filter(MistakeRecord.subject_id == subject_id)
    if topic and topic.strip():
        query = query.filter(MistakeRecord.canonical_topic.ilike(f"%{topic.strip()}%"))
    if status and status.strip().lower() in (STATUS_UNRESOLVED, STATUS_IMPROVING, STATUS_RESOLVED):
        query = query.filter(MistakeRecord.status == status.strip().lower())
    else:
        query = query.filter(MistakeRecord.status != STATUS_RESOLVED)
    if repeated_only:
        query = query.filter(MistakeRecord.mistake_count >= 2)

    records = (
        query.order_by(
            MistakeRecord.mistake_count.desc(),
            MistakeRecord.last_incorrect_at.desc(),
            MistakeRecord.id.desc(),
        )
        .limit(bounded_limit)
        .all()
    )
    return [start_retry_session(r) for r in records]


def submit_retry_session(
    session: MistakeRetrySession,
    selected_slot: int,
) -> dict[str, object]:
    """Grade a retry session authoritatively and update the parent MistakeRecord lifecycle."""
    locked_session = (
        MistakeRetrySession.query.filter_by(id=session.id, user_id=session.user_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if locked_session is None or locked_session.status != "active":
        raise RetryAlreadySubmittedError("Retry session has already been submitted.")

    mistake = (
        MistakeRecord.query.filter_by(id=locked_session.mistake_id, user_id=locked_session.user_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    options = list(locked_session.shuffled_options or [])
    if not (0 <= selected_slot < len(options)):
        raise ValueError("selected_slot is out of range for this retry question.")

    chosen = options[selected_slot]
    is_correct = int(chosen["original_index"]) == int(mistake.correct_index)
    now = _now_utc()

    locked_session.selected_slot = selected_slot
    locked_session.is_correct = is_correct
    locked_session.status = "submitted"
    locked_session.submitted_at = now

    mistake.retry_count += 1
    mistake.last_reviewed_at = now
    mistake.updated_at = now

    if is_correct:
        mistake.successful_retry_count += 1
        mistake.consecutive_correct_retries += 1
        if mistake.consecutive_correct_retries >= CONSECUTIVE_CORRECT_TO_RESOLVE:
            mistake.status = STATUS_RESOLVED
            mistake.resolved_at = now
        else:
            mistake.status = STATUS_IMPROVING
        occ_type = "retry_correct"
    else:
        mistake.mistake_count += 1
        mistake.consecutive_correct_retries = 0
        mistake.status = STATUS_UNRESOLVED
        mistake.resolved_at = None
        mistake.last_incorrect_at = now
        mistake.last_selected_index = int(chosen["original_index"])
        mistake.last_selected_text = str(chosen["text"])
        occ_type = "retry_incorrect"

    db.session.add(
        MistakeOccurrence(
            mistake_id=mistake.id,
            user_id=mistake.user_id,
            retry_session_id=session.id,
            selected_index=int(chosen["original_index"]),
            selected_text=str(chosen["text"]),
            is_correct=is_correct,
            occurrence_type=occ_type,
            created_at=now,
        )
    )
    db.session.flush()

    correct_slot = next(
        (int(opt["slot"]) for opt in options if int(opt["original_index"]) == int(mistake.correct_index)),
        None,
    )
    return {
        "session_id": session.id,
        "mistake_id": mistake.id,
        "selected_slot": selected_slot,
        "selected_text": str(chosen["text"]),
        "correct_slot": correct_slot,
        "correct_answer_text": mistake.correct_answer_text,
        "is_correct": is_correct,
        "explanation": mistake.explanation,
        "source_reference": mistake.source_reference,
        "mistake": mistake.to_dict(include_occurrences=True),
    }


def reopen_mistake(mistake: MistakeRecord) -> MistakeRecord:
    """Reopen a resolved mistake so the student can keep practicing it."""
    now = _now_utc()
    mistake.status = STATUS_UNRESOLVED
    mistake.consecutive_correct_retries = 0
    mistake.resolved_at = None
    mistake.updated_at = now
    db.session.add(
        MistakeOccurrence(
            mistake_id=mistake.id,
            user_id=mistake.user_id,
            is_correct=False,
            occurrence_type="reopened",
            created_at=now,
        )
    )
    db.session.flush()
    return mistake


def convert_mistake_to_flashcard(mistake: MistakeRecord) -> tuple[RevisionCard, bool]:
    """Create (or return existing) Smart Revision card linked to this mistake.

    Returns (card, created_bool). Never creates duplicate cards on repeated clicks.
    Locks the mistake row to prevent duplicate cards under concurrent requests.
    """
    locked = (
        MistakeRecord.query.filter_by(id=mistake.id, user_id=mistake.user_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if locked is not None:
        mistake = locked

    if mistake.linked_revision_card_id:
        existing = db.session.get(RevisionCard, mistake.linked_revision_card_id)
        if existing and existing.user_id == mistake.user_id:
            return existing, False
        mistake.linked_revision_card_id = None

    front = mistake.question_text.strip()
    existing_same = RevisionCard.query.filter_by(
        user_id=mistake.user_id,
        subject_id=mistake.subject_id,
        front_prompt=front,
    ).first()
    if existing_same:
        mistake.linked_revision_card_id = existing_same.id
        db.session.flush()
        return existing_same, False

    back_parts = [f"Correct Answer: {mistake.correct_answer_text.strip()}"]
    if (mistake.explanation or "").strip():
        back_parts.append(mistake.explanation.strip())
    back = "\n\n".join(back_parts)

    card = RevisionCard(
        user_id=mistake.user_id,
        subject_id=mistake.subject_id,
        topic_name=mistake.canonical_topic,
        front_prompt=front,
        back_answer=back,
        source_reference=mistake.source_reference,
    )
    db.session.add(card)
    db.session.flush()
    mistake.linked_revision_card_id = card.id
    mistake.updated_at = _now_utc()
    db.session.flush()
    return card, True


def get_mistake_topics(user_id: int, subject_id: int | None = None) -> list[str]:
    """Return sorted unique canonical topic names from the user's Mistake Notebook."""
    query = db.session.query(MistakeRecord.canonical_topic).filter_by(user_id=user_id)
    if subject_id is not None:
        query = query.filter_by(subject_id=subject_id)
    rows = query.distinct().order_by(MistakeRecord.canonical_topic.asc()).all()
    return [r[0] for r in rows if r[0]]


def get_mistake_summary(user_id: int) -> dict[str, object]:
    """Return real aggregate summary metrics for the user's Mistake Notebook."""
    records = MistakeRecord.query.filter_by(user_id=user_id).all()
    total_unique = len(records)
    total_occurrences = sum(r.mistake_count for r in records)
    unresolved = sum(1 for r in records if r.status == STATUS_UNRESOLVED)
    improving = sum(1 for r in records if r.status == STATUS_IMPROVING)
    resolved = sum(1 for r in records if r.status == STATUS_RESOLVED)
    repeated = sum(1 for r in records if r.mistake_count >= 2)

    topic_counts: dict[str, dict[str, object]] = {}
    for r in records:
        if r.status == STATUS_RESOLVED:
            continue
        key = f"{r.subject_id}:{r.canonical_topic}"
        bucket = topic_counts.setdefault(
            key,
            {
                "subject_id": r.subject_id,
                "subject_name": r.subject.name if r.subject else None,
                "canonical_topic": r.canonical_topic,
                "unresolved_count": 0,
                "total_occurrences": 0,
            },
        )
        bucket["unresolved_count"] = int(bucket["unresolved_count"]) + 1
        bucket["total_occurrences"] = int(bucket["total_occurrences"]) + r.mistake_count

    top_missed = None
    if topic_counts:
        top_missed = max(
            topic_counts.values(),
            key=lambda b: (int(b["total_occurrences"]), int(b["unresolved_count"])),
        )

    return {
        "total_unique_mistakes": total_unique,
        "total_occurrences": total_occurrences,
        "unresolved_count": unresolved,
        "improving_count": improving,
        "resolved_count": resolved,
        "repeated_count": repeated,
        "top_missed_topic": top_missed,
        "resolution_rule": {
            "consecutive_correct_to_resolve": CONSECUTIVE_CORRECT_TO_RESOLVE,
        },
    }


def backfill_historical_mistakes(
    *,
    user_id: int | None = None,
    dry_run: bool = True,
) -> dict[str, int]:
    """Explicit, dry-run-by-default idempotent backfill for historical submitted quizzes.

    Never auto-run against personal data. Skips incomplete or unrecoverable records safely.
    """
    q = QuizAttempt.query.filter_by(status="submitted")
    if user_id is not None:
        q = q.filter_by(user_id=user_id)
    attempts = q.order_by(QuizAttempt.submitted_at.asc(), QuizAttempt.id.asc()).all()

    stats = {"attempts_scanned": len(attempts), "candidates": 0, "skipped_incomplete": 0, "created": 0}
    for att in attempts:
        for resp in att.responses:
            if resp.is_correct is True:
                continue
            qb = resp.question
            if qb is None or not qb.options or not (0 <= qb.correct_index < len(qb.options)):
                stats["skipped_incomplete"] += 1
                continue
            stats["candidates"] += 1

        if not dry_run:
            try:
                res = record_quiz_attempt_mistakes(att, occurrence_kind="historical_backfill")
                stats["created"] += res["total_mistakes_saved"]
            except IntegrityError:
                db.session.rollback()

    if not dry_run:
        db.session.commit()
    return stats
