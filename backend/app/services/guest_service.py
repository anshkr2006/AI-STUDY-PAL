"""Guest Demo permission, quota enforcement, and status helpers."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import current_app, jsonify
from flask_login import current_user
from sqlalchemy import text

from app.extensions import db
from app.models.document import StudyDocument
from app.models.mentor import MentorConversation, MentorMessage, MentorUsage
from app.models.mock_exam import MockExamAttempt
from app.models.planner import StudyPlan
from app.models.pyq import PyqAnalysis
from app.models.quiz import QuizAttempt
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis
from app.models.user import User
from app.models.viva import VivaSession

_SEEDED_PDF_PREFIX = "demo_"


def is_guest_user(user: User | None = None) -> bool:
    target = user if user is not None else current_user
    return bool(target and getattr(target, "is_authenticated", True) and getattr(target, "is_guest", False))


def guest_restricted_response(action_label: str = "This action"):
    return (
        jsonify(
            {
                "error": f"{action_label} is not available in Guest Demo mode. Create a free account to continue.",
                "code": "GUEST_RESTRICTED",
            }
        ),
        403,
    )


def get_guest_limits() -> dict[str, int]:
    return {
        "subjects_max": 4,
        "extra_uploads_max": 3,
        "upload_max_bytes": int(current_app.config.get("GUEST_MAX_UPLOAD_BYTES", 5 * 1024 * 1024)),
        "quiz_attempts_max": 3,
        "mock_exam_attempts_max": 1,
        "viva_sessions_max": 1,
        "gemini_requests_max": int(current_app.config.get("GUEST_GEMINI_LIMIT", 3)),
        "syllabus_analyses_max": 3,
        "pyq_analyses_max": 3,
        "study_plans_max": 3,
        "mentor_messages_max": 10,
        "revision_cards_max": 12,
    }


def _count_guest_extra_uploads(user_id: int) -> int:
    return (
        StudyDocument.query.filter(
            StudyDocument.user_id == user_id,
            ~StudyDocument.stored_filename.startswith(_SEEDED_PDF_PREFIX),
        ).count()
    )


def _count_guest_gemini_used(user_id: int) -> int:
    rows = MentorUsage.query.filter_by(scope="user", user_id=user_id).all()
    return sum(int(r.request_count or 0) for r in rows)


def _demo_doc_ids(user_id: int) -> set[int]:
    rows = StudyDocument.query.filter(
        StudyDocument.user_id == user_id,
        StudyDocument.stored_filename.startswith(_SEEDED_PDF_PREFIX),
    ).all()
    return {int(r.id) for r in rows}


def _count_interactive_syllabus_analyses(user_id: int) -> int:
    demo_ids = _demo_doc_ids(user_id)
    rows = (
        SyllabusAnalysis.query.filter_by(user_id=user_id)
        .order_by(SyllabusAnalysis.id.asc())
        .all()
    )
    seeded_subjects: set[int] = set()
    interactive = 0
    for r in rows:
        if r.syllabus_document_id in demo_ids and r.subject_id not in seeded_subjects:
            seeded_subjects.add(r.subject_id)
            continue
        interactive += 1
    return interactive


def _count_interactive_pyq_analyses(user_id: int) -> int:
    demo_ids = _demo_doc_ids(user_id)
    rows = (
        PyqAnalysis.query.filter_by(user_id=user_id)
        .order_by(PyqAnalysis.id.asc())
        .all()
    )
    seeded_subjects: set[int] = set()
    interactive = 0
    for r in rows:
        doc_ids = {int(d) for d in (r.document_ids or [])}
        if doc_ids and doc_ids.issubset(demo_ids) and r.subject_id not in seeded_subjects:
            seeded_subjects.add(r.subject_id)
            continue
        interactive += 1
    return interactive


def _count_interactive_revision_cards(user_id: int) -> int:
    demo_ids = _demo_doc_ids(user_id)
    rows = RevisionCard.query.filter_by(user_id=user_id).all()
    interactive = 0
    for r in rows:
        ref = r.source_reference if isinstance(r.source_reference, dict) else {}
        if ref.get("seeded_demo") is True and ref.get("document_id") in demo_ids:
            continue
        title = str(ref.get("document_title") or "")
        if title.endswith("(Sample Demo)") and ref.get("document_id") is None:
            continue
        interactive += 1
    return interactive


def _count_interactive_study_plans(user_id: int) -> int:
    rows = StudyPlan.query.filter_by(user_id=user_id).order_by(StudyPlan.id.asc()).all()
    seeded_counted = False
    interactive = 0
    for r in rows:
        if not seeded_counted and r.title == "Sample Demo Study Plan — Operating Systems":
            seeded_counted = True
            continue
        interactive += 1
    return interactive


def _count_personal_subjects(user_id: int) -> int:
    return Subject.query.filter(
        Subject.user_id == user_id,
        (Subject.subject_code.is_(None))
        | (~Subject.subject_code.in_(("OS-301", "DBMS-302", "CN-303"))),
    ).count()


def get_guest_usage(user_id: int) -> dict[str, int]:
    return {
        "subjects_used": Subject.query.filter_by(user_id=user_id).count(),
        "extra_uploads_used": _count_guest_extra_uploads(user_id),
        "quiz_attempts_used": QuizAttempt.query.filter_by(user_id=user_id).count(),
        "mock_exam_attempts_used": MockExamAttempt.query.filter_by(user_id=user_id).count(),
        "viva_sessions_used": VivaSession.query.filter_by(user_id=user_id).count(),
        "gemini_requests_used": _count_guest_gemini_used(user_id),
        "syllabus_analyses_used": _count_interactive_syllabus_analyses(user_id),
        "pyq_analyses_used": _count_interactive_pyq_analyses(user_id),
        "study_plans_used": _count_interactive_study_plans(user_id),
        "mentor_messages_used": (
            MentorMessage.query.join(MentorConversation, MentorMessage.conversation_id == MentorConversation.id)
            .filter(MentorConversation.user_id == user_id, MentorMessage.role == "user")
            .count()
        ),
        "revision_cards_used": _count_interactive_revision_cards(user_id),
    }


def get_guest_status(user: User) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    exp = getattr(user, "guest_expires_at", None)
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    remaining_seconds = max(0, int((exp - now).total_seconds())) if exp is not None else 0
    return {
        "is_guest": bool(getattr(user, "is_guest", False)),
        "expires_at": exp.isoformat() if exp is not None else None,
        "remaining_seconds": remaining_seconds,
        "limits": get_guest_limits(),
        "usage": get_guest_usage(user.id),
    }


def check_guest_quota(user: User, quota_key: str):
    """Lock the guest User row and enforce server-side quota limits safely under concurrency.

    Returns ``None`` when permitted, or a ``(Response, status_code)`` tuple when blocked.
    """
    if not getattr(user, "is_guest", False):
        return None

    # Lock the guest user row (with_for_update on Postgres; write-lock UPDATE on SQLite)
    # so simultaneous requests serialize on the same guest session until commit/rollback.
    db.session.query(User).filter(User.id == user.id).with_for_update().first()
    db.session.execute(
        text("UPDATE users SET is_guest = is_guest WHERE id = :uid"),
        {"uid": user.id},
    )
    limits = get_guest_limits()
    usage = get_guest_usage(user.id)

    if quota_key == "subjects":
        if _count_personal_subjects(user.id) >= 1:
            return (
                jsonify(
                    {
                        "error": "Guest demo includes 3 sample subjects and allows 1 personal subject. Create a free account for unlimited subjects.",
                        "code": "GUEST_QUOTA_EXCEEDED",
                        "quota_key": quota_key,
                        "used": usage["subjects_used"],
                        "limit": limits["subjects_max"],
                    }
                ),
                403,
            )
        return None

    checks = {
        "subjects": ("subjects_used", "subjects_max", "Guest demo includes 3 sample subjects and allows 1 personal subject. Create a free account for unlimited subjects."),
        "uploads": ("extra_uploads_used", "extra_uploads_max", "Guest demo allows up to 3 personal PDF uploads (max 5 MB each). Create a free account for unlimited uploads."),
        "quiz_attempts": ("quiz_attempts_used", "quiz_attempts_max", "Guest demo allows up to 3 quiz attempts. Create a free account to continue practicing."),
        "mock_exam_attempts": ("mock_exam_attempts_used", "mock_exam_attempts_max", "Guest demo allows 1 mock exam attempt. Create a free account for unlimited mock exams."),
        "viva_sessions": ("viva_sessions_used", "viva_sessions_max", "Guest demo allows 1 AI Viva session. Create a free account to continue."),
        "syllabus_analyses": ("syllabus_analyses_used", "syllabus_analyses_max", "Guest demo syllabus analysis limit reached (3). Create a free account to continue."),
        "pyq_analyses": ("pyq_analyses_used", "pyq_analyses_max", "Guest demo PYQ analysis limit reached (3). Create a free account to continue."),
        "study_plans": ("study_plans_used", "study_plans_max", "Guest demo study plan generation limit reached (3). Create a free account to continue."),
        "mentor_messages": ("mentor_messages_used", "mentor_messages_max", "Guest demo AI Mentor message limit reached (10). Create a free account to continue."),
        "revision_cards": ("revision_cards_used", "revision_cards_max", "Guest demo revision card limit reached. Create a free account to add more cards."),
    }
    if quota_key not in checks:
        return None
    used_k, max_k, message = checks[quota_key]
    if int(usage[used_k]) >= int(limits[max_k]):
        return (
            jsonify(
                {
                    "error": message,
                    "code": "GUEST_QUOTA_EXCEEDED",
                    "quota_key": quota_key,
                    "used": usage[used_k],
                    "limit": limits[max_k],
                }
            ),
            403,
        )
    return None
