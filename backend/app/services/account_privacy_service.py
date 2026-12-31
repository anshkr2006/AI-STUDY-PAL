"""Account data export, privacy summary, and secure account deletion services."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4
import zipfile

from flask import current_app
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
from app.models.auth_security import (
    AuthSession,
    EmailVerificationChallenge,
    ExternalAuthIdentity,
    PasswordResetToken,
    PendingRegistration,
)
from app.models.document import DocumentPage, StudyDocument
from app.models.mentor import MentorConversation, MentorMessage, MentorUsage
from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession
from app.models.mock_exam import (
    MockExam,
    MockExamAttempt,
    MockExamQuestion,
    MockExamResponse,
    MockExamSection,
)
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.prerequisite import TopicPrerequisite
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard, RevisionLog
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User
from app.models.viva import VivaSession, VivaTurn
from app.services.auth_security_service import AuthSecurityError
from app.services.avatar_service import resolve_avatar_path
from app.services.document_storage import document_path
from app.services.storage_service import (
    active_storage_backend,
    avatar_object_key,
    delete_object_or_defer,
    document_object_key,
    get_avatar_bytes,
    open_document_stream,
    retry_pending_storage_deletions,
)
from app.services.profile_service import (
    _consume_user_otp_challenge,
    _issue_user_otp_challenge,
)

PURPOSE_DATA_EXPORT_OTP = "data_export_otp"
PURPOSE_ACCOUNT_DELETE_OTP = "account_delete_otp"
MAX_EXPORT_FILE_BYTES = 150 * 1024 * 1024
EXPORT_SCHEMA_VERSION = "1.0"


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _resolve_owned_document_file(user_id: int, stored_filename: str) -> Path | None:
    """Resolve a user-owned PDF across per-user subdirectory and legacy root path."""
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    try:
        sub_path = document_path(user_id, stored_filename)
        if sub_path.exists() and sub_path.is_file():
            return sub_path
    except ValueError:
        return None

    if re.fullmatch(r"[A-Za-z0-9_-]+\.pdf", stored_filename or ""):
        legacy_path = (root / stored_filename).resolve()
        if legacy_path.parent == root and legacy_path.exists() and legacy_path.is_file():
            return legacy_path
    return None


def send_data_export_otp(*, user: User, client_ip: str | None = None) -> dict[str, object]:
    """Send a purpose-scoped OTP before allowing a Google-only account to export data."""
    if user.password_hash:
        raise AuthSecurityError(
            "Verify with your account password to export your data.",
            400,
            code="password_verification_available",
        )
    return _issue_user_otp_challenge(
        user=user,
        purpose=PURPOSE_DATA_EXPORT_OTP,
        client_ip=client_ip,
    )


def send_account_delete_otp(*, user: User, client_ip: str | None = None) -> dict[str, object]:
    """Send a purpose-scoped OTP before allowing a Google-only account to delete itself."""
    if user.password_hash:
        raise AuthSecurityError(
            "Verify with your account password to delete your account.",
            400,
            code="password_verification_available",
        )
    return _issue_user_otp_challenge(
        user=user,
        purpose=PURPOSE_ACCOUNT_DELETE_OTP,
        client_ip=client_ip,
    )


def verify_fresh_identity(
    *,
    user: User,
    purpose: str,
    password: str = "",
    otp_code: str = "",
    google_credential: str = "",
    google_nonce: str = "",
) -> None:
    """Require fresh password or purpose-scoped OTP / Google re-authentication."""
    if user.password_hash:
        if not password or not user.check_password(password):
            raise AuthSecurityError(
                "Password is incorrect.",
                401,
                code="invalid_password",
            )
        return

    if otp_code and otp_code.strip():
        _consume_user_otp_challenge(
            user=user,
            purpose=purpose,
            otp_code=otp_code,
        )
        db.session.commit()
        return

    if google_credential and google_nonce:
        from app.services.google_auth_service import verify_google_id_token

        verified_google = verify_google_id_token(
            credential=google_credential,
            expected_nonce=google_nonce,
        )
        linked = ExternalAuthIdentity.query.filter_by(
            user_id=user.id,
            provider="google",
            provider_subject=verified_google["sub"],
        ).first()
        if linked is None:
            raise AuthSecurityError(
                "Google re-authentication did not match your linked Google account.",
                403,
                code="google_reauth_mismatch",
            )
        return

    raise AuthSecurityError(
        "Fresh verification via email OTP or Google re-authentication is required.",
        403,
        code="fresh_verification_required",
    )


def get_account_deletion_summary(user: User) -> dict[str, object]:
    """Return exact counts of user-owned records before account deletion."""
    now = datetime.now(timezone.utc)
    return {
        "counts": {
            "subjects": Subject.query.filter_by(user_id=user.id).count(),
            "study_documents": StudyDocument.query.filter_by(user_id=user.id).count(),
            "quiz_attempts": QuizAttempt.query.filter_by(user_id=user.id).count(),
            "mock_exam_attempts": MockExamAttempt.query.filter_by(user_id=user.id).count(),
            "mistake_records": MistakeRecord.query.filter_by(user_id=user.id).count(),
            "revision_cards": RevisionCard.query.filter_by(user_id=user.id).count(),
            "study_plans": StudyPlan.query.filter_by(user_id=user.id).count(),
            "viva_sessions": VivaSession.query.filter_by(user_id=user.id).count(),
            "mentor_conversations": MentorConversation.query.filter_by(user_id=user.id).count(),
            "active_sessions": AuthSession.query.filter(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            ).count(),
        },
        "has_password": bool(user.password_hash),
        "google_connected": ExternalAuthIdentity.query.filter_by(
            user_id=user.id, provider="google"
        ).first()
        is not None,
    }


def build_user_data_export_zip(user: User) -> tuple[Path, str]:
    """Build a sanitized ZIP archive of user-owned data and return (temp_path, download_name)."""
    uid = user.id
    subjects = Subject.query.filter_by(user_id=uid).order_by(Subject.id.asc()).all()
    documents = StudyDocument.query.filter_by(user_id=uid).order_by(StudyDocument.id.asc()).all()
    doc_ids = [d.id for d in documents]
    pages = (
        DocumentPage.query.filter(DocumentPage.document_id.in_(doc_ids))
        .order_by(DocumentPage.document_id.asc(), DocumentPage.page_number.asc())
        .all()
        if doc_ids
        else []
    )
    pages_by_doc: dict[int, list[dict[str, object]]] = {}
    for p in pages:
        pages_by_doc.setdefault(p.document_id, []).append(
            {"page_number": p.page_number, "text_content": p.text_content}
        )

    syllabus_analyses = SyllabusAnalysis.query.filter_by(user_id=uid).order_by(SyllabusAnalysis.id.asc()).all()
    sa_ids = [s.id for s in syllabus_analyses]
    syllabus_topics = (
        SyllabusTopic.query.filter(SyllabusTopic.analysis_id.in_(sa_ids)).order_by(SyllabusTopic.id.asc()).all()
        if sa_ids
        else []
    )
    prerequisites = TopicPrerequisite.query.filter_by(user_id=uid).order_by(TopicPrerequisite.id.asc()).all()
    pyq_analyses = PyqAnalysis.query.filter_by(user_id=uid).order_by(PyqAnalysis.id.asc()).all()
    pa_ids = [p.id for p in pyq_analyses]
    pyq_questions = (
        PyqQuestion.query.filter(PyqQuestion.analysis_id.in_(pa_ids)).order_by(PyqQuestion.id.asc()).all()
        if pa_ids
        else []
    )

    quiz_bank = QuizQuestionBank.query.filter_by(user_id=uid).order_by(QuizQuestionBank.id.asc()).all()
    quiz_attempts = QuizAttempt.query.filter_by(user_id=uid).order_by(QuizAttempt.id.asc()).all()
    qa_ids = [a.id for a in quiz_attempts]
    quiz_responses = (
        QuizResponse.query.filter(QuizResponse.attempt_id.in_(qa_ids)).order_by(QuizResponse.id.asc()).all()
        if qa_ids
        else []
    )

    adaptive_sessions = AdaptiveSession.query.filter_by(user_id=uid).order_by(AdaptiveSession.id.asc()).all()
    as_ids = [s.id for s in adaptive_sessions]
    adaptive_items = (
        AdaptiveSessionItem.query.filter(AdaptiveSessionItem.session_id.in_(as_ids)).order_by(AdaptiveSessionItem.id.asc()).all()
        if as_ids
        else []
    )

    mistakes = MistakeRecord.query.filter_by(user_id=uid).order_by(MistakeRecord.id.asc()).all()
    mistake_occurrences = MistakeOccurrence.query.filter_by(user_id=uid).order_by(MistakeOccurrence.id.asc()).all()
    mistake_retries = MistakeRetrySession.query.filter_by(user_id=uid).order_by(MistakeRetrySession.id.asc()).all()
    revision_cards = RevisionCard.query.filter_by(user_id=uid).order_by(RevisionCard.id.asc()).all()
    revision_logs = RevisionLog.query.filter_by(user_id=uid).order_by(RevisionLog.id.asc()).all()

    mock_exams = MockExam.query.filter_by(user_id=uid).order_by(MockExam.id.asc()).all()
    me_ids = [m.id for m in mock_exams]
    mock_sections = (
        MockExamSection.query.filter(MockExamSection.exam_id.in_(me_ids)).order_by(MockExamSection.id.asc()).all()
        if me_ids
        else []
    )
    mock_questions = (
        MockExamQuestion.query.filter(MockExamQuestion.exam_id.in_(me_ids)).order_by(MockExamQuestion.id.asc()).all()
        if me_ids
        else []
    )
    mock_attempts = MockExamAttempt.query.filter_by(user_id=uid).order_by(MockExamAttempt.id.asc()).all()
    ma_ids = [a.id for a in mock_attempts]
    mock_responses = (
        MockExamResponse.query.filter(MockExamResponse.attempt_id.in_(ma_ids)).order_by(MockExamResponse.id.asc()).all()
        if ma_ids
        else []
    )

    study_plans = StudyPlan.query.filter_by(user_id=uid).order_by(StudyPlan.id.asc()).all()
    sp_ids = [p.id for p in study_plans]
    study_tasks = (
        StudyPlanTask.query.filter(StudyPlanTask.plan_id.in_(sp_ids)).order_by(StudyPlanTask.id.asc()).all()
        if sp_ids
        else []
    )

    viva_sessions = VivaSession.query.filter_by(user_id=uid).order_by(VivaSession.id.asc()).all()
    vs_ids = [v.id for v in viva_sessions]
    viva_turns = (
        VivaTurn.query.filter(VivaTurn.session_id.in_(vs_ids)).order_by(VivaTurn.id.asc()).all()
        if vs_ids
        else []
    )

    mentor_convs = MentorConversation.query.filter_by(user_id=uid).order_by(MentorConversation.id.asc()).all()
    mentor_msgs = MentorMessage.query.filter_by(user_id=uid).order_by(MentorMessage.id.asc()).all()
    mentor_usage = MentorUsage.query.filter_by(user_id=uid).order_by(MentorUsage.id.asc()).all()

    google_identities = ExternalAuthIdentity.query.filter_by(user_id=uid).all()
    sessions = AuthSession.query.filter_by(user_id=uid).order_by(AuthSession.created_at.desc()).all()

    json_payloads = {
        "profile.json": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "email_verified": bool(user.email_verified),
            "email_verified_at": _iso(user.email_verified_at),
            "created_at": _iso(user.created_at),
            "updated_at": _iso(user.updated_at),
            "preferences": {
                "default_daily_hours": user.default_daily_hours,
                "default_quiz_difficulty": user.default_quiz_difficulty,
                "external_ai_consent": bool(user.external_ai_consent),
            },
            "connected_providers": [
                {
                    "provider": gi.provider,
                    "provider_email": gi.provider_email,
                    "email_verified": bool(gi.email_verified),
                    "created_at": _iso(gi.created_at),
                    "last_login_at": _iso(gi.last_login_at),
                }
                for gi in google_identities
            ],
            "sessions": [
                {
                    "id": s.public_id,
                    "browser_name": s.browser_name,
                    "os_name": s.os_name,
                    "device_category": s.device_category,
                    "auth_method": s.auth_method,
                    "is_remembered": bool(s.is_remembered),
                    "created_at": _iso(s.created_at),
                    "last_activity_at": _iso(s.last_activity_at),
                    "expires_at": _iso(s.expires_at),
                    "revoked_at": _iso(s.revoked_at),
                    "revocation_reason": s.revocation_reason,
                }
                for s in sessions
            ],
        },
        "subjects.json": [
            {
                "id": s.id,
                "name": s.name,
                "subject_code": s.subject_code,
                "semester": s.semester,
                "description": s.description,
                "created_at": _iso(s.created_at),
            }
            for s in subjects
        ],
        "documents.json": [
            {
                "id": d.id,
                "subject_id": d.subject_id,
                "title": d.title,
                "category": d.category,
                "original_filename": d.original_filename,
                "page_count": d.page_count,
                "file_size_bytes": getattr(d, "file_size", None),
                "created_at": _iso(d.created_at),
                "pages": pages_by_doc.get(d.id, []),
            }
            for d in documents
        ],
        "syllabus_and_pyq.json": {
            "syllabus_analyses": [
                {
                    "id": s.id,
                    "subject_id": s.subject_id,
                    "syllabus_document_id": s.syllabus_document_id,
                    "note_document_ids": s.note_document_ids,
                    "overall_coverage": s.overall_coverage,
                    "method_used": s.method_used,
                    "created_at": _iso(s.created_at),
                }
                for s in syllabus_analyses
            ],
            "syllabus_topics": [
                {
                    "id": t.id,
                    "analysis_id": t.analysis_id,
                    "unit_name": t.unit_name,
                    "topic_name": t.topic_name,
                    "status": t.status,
                    "coverage_score": t.coverage_score,
                }
                for t in syllabus_topics
            ],
            "topic_prerequisites": [
                {
                    "id": pr.id,
                    "subject_id": pr.subject_id,
                    "topic_name": pr.topic_name,
                    "prerequisite_topic": pr.prerequisite_topic,
                }
                for pr in prerequisites
            ],
            "pyq_analyses": [
                {
                    "id": p.id,
                    "subject_id": p.subject_id,
                    "document_ids": p.document_ids,
                    "total_questions": p.total_questions,
                    "created_at": _iso(p.created_at),
                }
                for p in pyq_analyses
            ],
            "pyq_questions": [
                {
                    "id": q.id,
                    "analysis_id": q.analysis_id,
                    "document_id": q.document_id,
                    "question_text": q.question_text,
                    "topic_name": q.topic_name,
                    "marks": q.marks,
                    "exam_year": q.exam_year,
                }
                for q in pyq_questions
            ],
        },
        "quizzes_and_adaptive.json": {
            "question_bank": [
                {
                    "id": q.id,
                    "subject_id": q.subject_id,
                    "topic_name": q.topic_name,
                    "difficulty": q.difficulty,
                    "question_text": q.question_text,
                    "options": q.options,
                    "correct_index": q.correct_index,
                    "explanation": q.explanation,
                }
                for q in quiz_bank
            ],
            "quiz_attempts": [
                {
                    "id": a.id,
                    "subject_id": a.subject_id,
                    "topic_name": a.topic_name,
                    "difficulty": a.difficulty,
                    "total_questions": a.total_questions,
                    "correct_count": a.correct_count,
                    "score_percent": a.score_percent,
                    "created_at": _iso(a.created_at),
                    "submitted_at": _iso(a.submitted_at),
                }
                for a in quiz_attempts
            ],
            "quiz_responses": [
                {
                    "id": r.id,
                    "attempt_id": r.attempt_id,
                    "question_id": r.question_id,
                    "selected_index": r.selected_index,
                    "is_correct": r.is_correct,
                }
                for r in quiz_responses
            ],
            "adaptive_sessions": [
                {
                    "id": s.id,
                    "subject_id": s.subject_id,
                    "status": s.status,
                    "created_at": _iso(s.created_at),
                    "completed_at": _iso(s.completed_at),
                }
                for s in adaptive_sessions
            ],
            "adaptive_session_items": [
                {
                    "id": it.id,
                    "session_id": it.session_id,
                    "canonical_topic": it.canonical_topic,
                    "is_correct": it.is_correct,
                    "submitted_at": _iso(it.submitted_at),
                }
                for it in adaptive_items
            ],
        },
        "mistakes_and_revision.json": {
            "mistake_records": [
                {
                    "id": m.id,
                    "subject_id": m.subject_id,
                    "canonical_topic": m.canonical_topic,
                    "question_text": m.question_text,
                    "status": m.status,
                    "mistake_count": m.mistake_count,
                    "created_at": _iso(m.created_at),
                }
                for m in mistakes
            ],
            "mistake_occurrences": [
                {"id": o.id, "mistake_id": o.mistake_id, "occurrence_type": o.occurrence_type, "created_at": _iso(o.created_at)}
                for o in mistake_occurrences
            ],
            "mistake_retry_sessions": [
                {"id": r.id, "mistake_id": r.mistake_id, "status": r.status, "created_at": _iso(r.created_at)}
                for r in mistake_retries
            ],
            "revision_cards": [
                {
                    "id": c.id,
                    "subject_id": c.subject_id,
                    "topic_name": c.topic_name,
                    "front_prompt": c.front_prompt,
                    "back_answer": c.back_answer,
                    "repetitions": c.repetitions,
                    "interval_days": c.interval_days,
                    "ease_factor": c.ease_factor,
                    "next_review_date": str(c.next_review_date) if c.next_review_date else None,
                }
                for c in revision_cards
            ],
            "revision_logs": [
                {"id": l.id, "card_id": l.card_id, "quality": l.quality, "reviewed_at": _iso(l.reviewed_at)}
                for l in revision_logs
            ],
        },
        "mock_exams.json": {
            "mock_exams": [
                {
                    "id": e.id,
                    "subject_id": e.subject_id,
                    "title": e.title,
                    "mode": e.mode,
                    "total_marks": e.total_marks,
                    "duration_minutes": e.duration_minutes,
                    "created_at": _iso(e.created_at),
                }
                for e in mock_exams
            ],
            "mock_exam_sections": [
                {
                    "id": s.id,
                    "exam_id": s.exam_id,
                    "name": s.name,
                    "question_type": s.question_type,
                    "marks_per_question": s.marks_per_question,
                    "total_marks": s.total_marks,
                }
                for s in mock_sections
            ],
            "mock_exam_questions": [
                {
                    "id": q.id,
                    "exam_id": q.exam_id,
                    "section_id": q.section_id,
                    "canonical_topic": q.canonical_topic,
                    "question_type": q.question_type,
                    "question_text": q.question_text,
                    "marks": q.marks,
                }
                for q in mock_questions
            ],
            "mock_exam_attempts": [
                {
                    "id": a.id,
                    "exam_id": a.exam_id,
                    "status": a.status,
                    "result_summary": a.result_summary,
                    "started_at": _iso(a.started_at),
                    "submitted_at": _iso(a.submitted_at),
                }
                for a in mock_attempts
            ],
            "mock_exam_responses": [
                {
                    "id": r.id,
                    "attempt_id": r.attempt_id,
                    "question_id": r.question_id,
                    "selected_index": r.selected_index,
                    "descriptive_text": r.descriptive_text,
                    "awarded_marks": r.awarded_marks,
                    "is_correct": r.is_correct,
                    "grading_status": r.grading_status,
                }
                for r in mock_responses
            ],
        },
        "study_planner.json": {
            "study_plans": [
                {"id": p.id, "title": p.title, "exam_date": str(p.exam_date), "daily_hours": p.daily_hours, "created_at": _iso(p.created_at)}
                for p in study_plans
            ],
            "study_plan_tasks": [
                {"id": t.id, "plan_id": t.plan_id, "subject_id": t.subject_id, "topic_name": t.topic_name, "scheduled_date": str(t.scheduled_date) if t.scheduled_date else None, "status": t.status}
                for t in study_tasks
            ],
        },
        "viva_and_mentor.json": {
            "viva_sessions": [
                {"id": v.id, "subject_id": v.subject_id, "topic_name": v.topic_name, "status": v.status, "created_at": _iso(v.created_at)}
                for v in viva_sessions
            ],
            "viva_turns": [
                {"id": vt.id, "session_id": vt.session_id, "question_text": vt.question_text, "student_answer": vt.student_answer, "score": vt.score}
                for vt in viva_turns
            ],
            "mentor_conversations": [
                {"id": mc.id, "subject_id": mc.subject_id, "title": mc.title, "created_at": _iso(mc.created_at)}
                for mc in mentor_convs
            ],
            "mentor_messages": [
                {"id": mm.id, "conversation_id": mm.conversation_id, "role": mm.role, "content": mm.content, "created_at": _iso(mm.created_at)}
                for mm in mentor_msgs
            ],
            "mentor_usage": [
                {"id": mu.id, "usage_date": str(mu.usage_date), "request_count": mu.request_count}
                for mu in mentor_usage
            ],
        },
    }

    tmp_fd, tmp_path_str = tempfile.mkstemp(prefix="asp_export_", suffix=".zip")
    os.close(tmp_fd)
    tmp_path = Path(tmp_path_str)
    included_files = list(json_payloads.keys())
    total_binary_bytes = 0

    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, payload in json_payloads.items():
                zf.writestr(name, json.dumps(payload, indent=2, ensure_ascii=False))

            for doc in documents:
                try:
                    stream, size_hint = open_document_stream(uid, doc.stored_filename)
                except (FileNotFoundError, ValueError, Exception):
                    continue
                try:
                    raw_pdf = stream.read()
                finally:
                    stream.close()
                size = size_hint if size_hint is not None else len(raw_pdf)
                if total_binary_bytes + size > MAX_EXPORT_FILE_BYTES:
                    continue
                total_binary_bytes += size
                safe_orig = secure_filename(doc.original_filename) or f"document_{doc.id}.pdf"
                arc_name = f"files/documents/{doc.id}_{safe_orig}"
                zf.writestr(arc_name, raw_pdf)
                included_files.append(arc_name)

            if user.avatar_filename:
                av_bytes = get_avatar_bytes(uid, user.avatar_filename)
                if av_bytes:
                    safe_av = secure_filename(user.avatar_filename) or "avatar.webp"
                    arc_name = f"files/avatar/{safe_av}"
                    zf.writestr(arc_name, av_bytes)
                    included_files.append(arc_name)

            manifest = {
                "schema_version": EXPORT_SCHEMA_VERSION,
                "generator": "AI Study Pal",
                "exported_at_utc": datetime.now(timezone.utc).isoformat(),
                "user_id": uid,
                "included_files": ["manifest.json", *included_files],
                "counts": {
                    "subjects": len(subjects),
                    "study_documents": len(documents),
                    "quiz_attempts": len(quiz_attempts),
                    "mock_exam_attempts": len(mock_attempts),
                    "mistake_records": len(mistakes),
                    "revision_cards": len(revision_cards),
                    "study_plans": len(study_plans),
                    "viva_sessions": len(viva_sessions),
                    "mentor_conversations": len(mentor_convs),
                },
                "excluded_sensitive_fields": [
                    "password_hash",
                    "credential_digest",
                    "auth_secret",
                    "otp_hmac",
                    "challenge_nonce",
                    "token_digest",
                    "provider_subject",
                    "api_keys",
                ],
            }
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    return tmp_path, f"ai-study-pal-export-{date_tag}.zip"


def _delete_or_quarantine_file(path: Path, allowed_root: Path) -> bool:
    """Delete a file inside allowed_root, or quarantine to hidden .pending-delete on OSError."""
    resolved = path.resolve()
    root_resolved = allowed_root.resolve()
    if root_resolved != resolved and root_resolved not in resolved.parents:
        return True
    if not resolved.exists():
        return True
    try:
        resolved.unlink()
        return True
    except OSError:
        try:
            quarantine = resolved.with_name(f".{resolved.name}.{uuid4().hex}.pending-delete")
            resolved.rename(quarantine)
        except OSError:
            pass
        return False


def retry_pending_privacy_deletions() -> int:
    """Idempotent recovery for crash-interrupted account deletions and .pending-delete files."""
    removed = 0
    try:
        removed += retry_pending_storage_deletions()
    except Exception:
        current_app.logger.exception("Could not retry pending cloud storage deletions.")
    raw_upload_root = current_app.config.get("UPLOAD_FOLDER")
    raw_avatar_root = current_app.config.get("AVATAR_UPLOAD_FOLDER")
    upload_root = Path(raw_upload_root).resolve() if raw_upload_root else None
    avatar_root = Path(raw_avatar_root).resolve() if raw_avatar_root else None

    if upload_root and upload_root.exists():
        for journal_path in upload_root.glob(".pending-account-cleanup.*.json"):
            try:
                data = json.loads(journal_path.read_text(encoding="utf-8"))
                j_user_id = int(data.get("user_id"))
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                continue

            # Only delete files if the User row is confirmed absent (commit succeeded).
            if db.session.get(User, j_user_id) is not None:
                journal_path.unlink(missing_ok=True)
                continue

            all_done = True
            for raw_doc in data.get("doc_files") or []:
                p = Path(raw_doc)
                if p.exists():
                    if _delete_or_quarantine_file(p, upload_root):
                        removed += 1
                    else:
                        all_done = False
            raw_subdir = data.get("user_subdir")
            if raw_subdir:
                subdir = Path(raw_subdir)
                if subdir.exists() and subdir.is_dir():
                    try:
                        subdir.rmdir()
                    except OSError:
                        pass
            raw_av = data.get("avatar_file")
            if raw_av and avatar_root:
                ap = Path(raw_av)
                if ap.exists():
                    if _delete_or_quarantine_file(ap, avatar_root):
                        removed += 1
                    else:
                        all_done = False
            if all_done:
                journal_path.unlink(missing_ok=True)

    for root in (upload_root, avatar_root):
        if not root or not root.exists():
            continue
        for candidate in root.rglob("*.pending-delete"):
            if candidate.is_file():
                try:
                    candidate.unlink()
                    removed += 1
                except OSError:
                    pass
    return removed


def delete_user_account_permanently(
    *,
    user_id: int,
    acknowledge: bool,
    confirmation: str,
    password: str = "",
    otp_code: str = "",
    google_credential: str = "",
    google_nonce: str = "",
) -> dict[str, object]:
    """Atomically delete all DB records for user_id, then remove owned files."""
    if not acknowledge or str(confirmation or "").strip() != "DELETE":
        raise AuthSecurityError(
            "You must acknowledge permanent deletion and type DELETE to confirm.",
            400,
            code="deletion_confirmation_required",
        )

    locked_user = (
        db.session.query(User)
        .populate_existing()
        .filter(User.id == user_id)
        .with_for_update()
        .first()
    )
    if locked_user is None:
        raise AuthSecurityError("Account not found.", 404, code="account_not_found")

    verify_fresh_identity(
        user=locked_user,
        purpose=PURPOSE_ACCOUNT_DELETE_OTP,
        password=password,
        otp_code=otp_code,
        google_credential=google_credential,
        google_nonce=google_nonce,
    )

    return purge_user_workspace(locked_user)


def purge_user_workspace(locked_user: User) -> dict[str, bool]:
    """Delete all DB rows, private uploads, and avatars for a locked User row."""
    user_id = locked_user.id
    backend = active_storage_backend()
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    avatar_root = Path(current_app.config["AVATAR_UPLOAD_FOLDER"]).resolve()

    owned_doc_paths: list[Path] = []
    cloud_keys: list[str] = []
    for doc in StudyDocument.query.filter_by(user_id=user_id).all():
        if backend == "s3":
            try:
                cloud_keys.append(document_object_key(user_id, doc.stored_filename))
            except ValueError:
                pass
        else:
            resolved_doc = _resolve_owned_document_file(user_id, doc.stored_filename)
            if resolved_doc is not None:
                owned_doc_paths.append(resolved_doc)

    owned_avatar_path = None
    if locked_user.avatar_filename:
        if backend == "s3":
            try:
                cloud_keys.append(avatar_object_key(user_id, locked_user.avatar_filename))
            except ValueError:
                pass
        else:
            owned_avatar_path = resolve_avatar_path(locked_user.avatar_filename)
    user_email = locked_user.email

    # Explicit leaf-to-root deletion ensures complete removal on both SQLite and PostgreSQL.
    sa_ids = [r[0] for r in db.session.query(SyllabusAnalysis.id).filter_by(user_id=user_id).all()]
    pa_ids = [r[0] for r in db.session.query(PyqAnalysis.id).filter_by(user_id=user_id).all()]
    doc_ids = [r[0] for r in db.session.query(StudyDocument.id).filter_by(user_id=user_id).all()]
    qa_ids = [r[0] for r in db.session.query(QuizAttempt.id).filter_by(user_id=user_id).all()]
    as_ids = [r[0] for r in db.session.query(AdaptiveSession.id).filter_by(user_id=user_id).all()]
    me_ids = [r[0] for r in db.session.query(MockExam.id).filter_by(user_id=user_id).all()]
    ma_ids = [r[0] for r in db.session.query(MockExamAttempt.id).filter_by(user_id=user_id).all()]
    sp_ids = [r[0] for r in db.session.query(StudyPlan.id).filter_by(user_id=user_id).all()]
    vs_ids = [r[0] for r in db.session.query(VivaSession.id).filter_by(user_id=user_id).all()]

    if ma_ids:
        MockExamResponse.query.filter(MockExamResponse.attempt_id.in_(ma_ids)).delete(synchronize_session=False)
    MockExamAttempt.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    if me_ids:
        MockExamQuestion.query.filter(MockExamQuestion.exam_id.in_(me_ids)).delete(synchronize_session=False)
        MockExamSection.query.filter(MockExamSection.exam_id.in_(me_ids)).delete(synchronize_session=False)
    MockExam.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if as_ids:
        AdaptiveSessionItem.query.filter(AdaptiveSessionItem.session_id.in_(as_ids)).delete(synchronize_session=False)
    AdaptiveSession.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    MistakeRetrySession.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    MistakeOccurrence.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    MistakeRecord.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    RevisionLog.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    RevisionCard.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if qa_ids:
        QuizResponse.query.filter(QuizResponse.attempt_id.in_(qa_ids)).delete(synchronize_session=False)
    QuizAttempt.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    QuizQuestionBank.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if vs_ids:
        VivaTurn.query.filter(VivaTurn.session_id.in_(vs_ids)).delete(synchronize_session=False)
    VivaSession.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    MentorMessage.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    MentorConversation.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    MentorUsage.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if sp_ids:
        StudyPlanTask.query.filter(StudyPlanTask.plan_id.in_(sp_ids)).delete(synchronize_session=False)
    StudyPlan.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    TopicPrerequisite.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    if pa_ids:
        PyqQuestion.query.filter(PyqQuestion.analysis_id.in_(pa_ids)).delete(synchronize_session=False)
    PyqAnalysis.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if sa_ids:
        SyllabusTopic.query.filter(SyllabusTopic.analysis_id.in_(sa_ids)).delete(synchronize_session=False)
    SyllabusAnalysis.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    if doc_ids:
        DocumentPage.query.filter(DocumentPage.document_id.in_(doc_ids)).delete(synchronize_session=False)
    StudyDocument.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    Subject.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    EmailVerificationChallenge.query.filter(
        or_(
            EmailVerificationChallenge.user_id == user_id,
            EmailVerificationChallenge.email == user_email,
        )
    ).delete(synchronize_session=False)
    PendingRegistration.query.filter_by(email=user_email).delete(synchronize_session=False)
    PasswordResetToken.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    ExternalAuthIdentity.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    AuthSession.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    deleted_users = User.query.filter_by(id=user_id).delete(synchronize_session=False)
    if deleted_users != 1:
        db.session.rollback()
        raise AuthSecurityError("Account not found.", 404, code="account_not_found")

    journal_path = None
    if owned_doc_paths or owned_avatar_path is not None:
        upload_root.mkdir(parents=True, exist_ok=True)
        journal_path = upload_root / f".pending-account-cleanup.{user_id}.{uuid4().hex}.json"
        journal_path.write_text(
            json.dumps(
                {
                    "user_id": user_id,
                    "doc_files": [str(p) for p in owned_doc_paths],
                    "user_subdir": str(upload_root / str(user_id)),
                    "avatar_file": str(owned_avatar_path) if owned_avatar_path else None,
                }
            ),
            encoding="utf-8",
        )

    try:
        db.session.commit()
    except Exception:
        if journal_path is not None:
            journal_path.unlink(missing_ok=True)
        raise

    # Post-commit storage cleanup (never irreversible before DB commit)
    pending_cleanup = False
    for ckey in cloud_keys:
        if delete_object_or_defer("s3", ckey):
            pending_cleanup = True
    for doc_file in owned_doc_paths:
        if not _delete_or_quarantine_file(doc_file, upload_root):
            pending_cleanup = True
    user_subdir = upload_root / str(user_id)
    if user_subdir.exists() and user_subdir.is_dir():
        try:
            user_subdir.rmdir()
        except OSError:
            pass
    if owned_avatar_path is not None:
        if not _delete_or_quarantine_file(owned_avatar_path, avatar_root):
            pending_cleanup = True

    if journal_path is not None and not pending_cleanup:
        journal_path.unlink(missing_ok=True)

    retry_pending_privacy_deletions()

    return {
        "deleted": True,
        "pending_file_cleanup": pending_cleanup,
    }
