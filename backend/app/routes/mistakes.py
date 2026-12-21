"""Protected REST API for the Intelligent Mistake Notebook (Phase 8B)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.mistake import (
    MISTAKE_STATUSES,
    MistakeRecord,
    MistakeRetrySession,
)
from app.services.mistake_service import (
    RetryAlreadySubmittedError,
    convert_mistake_to_flashcard,
    get_mistake_summary,
    get_mistake_topics,
    reopen_mistake,
    start_batch_retry_sessions,
    start_retry_session,
    submit_retry_session,
)

mistakes_bp = Blueprint("mistakes", __name__)


def _get_owned_mistake(mistake_id: int) -> MistakeRecord | None:
    return MistakeRecord.query.filter_by(id=mistake_id, user_id=current_user.id).first()


@mistakes_bp.route("/summary", methods=["GET"])
@login_required
def summary():
    """Return aggregate statistics for the authenticated user's Mistake Notebook."""
    return jsonify({"summary": get_mistake_summary(current_user.id)}), 200


@mistakes_bp.route("", methods=["GET"])
@login_required
def list_mistakes():
    """List mistakes with filtering, search, sorting, and bounded pagination."""
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(50, int(request.args.get("per_page", 20))))
    except ValueError:
        return jsonify({"error": "Invalid pagination parameters."}), 400

    query = MistakeRecord.query.filter_by(user_id=current_user.id)

    subject_raw = request.args.get("subject_id", "").strip()
    selected_subject_id: int | None = None
    if subject_raw:
        try:
            selected_subject_id = int(subject_raw)
            query = query.filter(MistakeRecord.subject_id == selected_subject_id)
        except ValueError:
            return jsonify({"error": "Invalid subject_id filter."}), 400

    topic = request.args.get("topic", "").strip()
    if topic:
        query = query.filter(MistakeRecord.canonical_topic.ilike(f"%{topic}%"))

    status = request.args.get("status", "").strip().lower()
    if status:
        if status not in MISTAKE_STATUSES:
            return jsonify({"error": "Invalid status filter."}), 400
        query = query.filter(MistakeRecord.status == status)

    repeated = request.args.get("repeated", "").strip().lower()
    if repeated in ("1", "true", "yes"):
        query = query.filter(MistakeRecord.mistake_count >= 2)

    search = request.args.get("search", "").strip()
    if search:
        pat = f"%{search}%"
        query = query.filter(
            or_(
                MistakeRecord.question_text.ilike(pat),
                MistakeRecord.canonical_topic.ilike(pat),
                MistakeRecord.explanation.ilike(pat),
            )
        )

    sort = request.args.get("sort", "recent").strip().lower()
    if sort == "frequent":
        query = query.order_by(
            MistakeRecord.mistake_count.desc(),
            MistakeRecord.last_incorrect_at.desc(),
            MistakeRecord.id.desc(),
        )
    else:
        query = query.order_by(
            MistakeRecord.last_incorrect_at.desc(),
            MistakeRecord.id.desc(),
        )

    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return (
        jsonify(
            {
                "mistakes": [m.to_dict(include_occurrences=False) for m in items],
                "total": total,
                "page": page,
                "per_page": per_page,
                "topics": get_mistake_topics(current_user.id, subject_id=selected_subject_id),
                "summary": get_mistake_summary(current_user.id),
            }
        ),
        200,
    )


@mistakes_bp.route("/<int:mistake_id>", methods=["GET"])
@login_required
def get_mistake_detail(mistake_id: int):
    """Fetch a single mistake with its full occurrence history."""
    mistake = _get_owned_mistake(mistake_id)
    if mistake is None:
        return jsonify({"error": "Mistake record not found."}), 404
    return jsonify({"mistake": mistake.to_dict(include_occurrences=True)}), 200


@mistakes_bp.route("/<int:mistake_id>/retry/start", methods=["POST"])
@login_required
def retry_start(mistake_id: int):
    """Start a server-controlled retry session (hiding answer & explanation)."""
    mistake = _get_owned_mistake(mistake_id)
    if mistake is None:
        return jsonify({"error": "Mistake record not found."}), 404
    try:
        session = start_retry_session(mistake)
        db.session.commit()
        return jsonify({"retry": session.to_public_dict()}), 201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to start retry session."}), 500


@mistakes_bp.route("/retry/batch/start", methods=["POST"])
@login_required
def retry_batch_start():
    """Start a server-controlled batch retry session for filtered mistakes."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = None
    if payload.get("subject_id") not in (None, ""):
        try:
            subject_id = int(payload["subject_id"])
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid subject_id filter."}), 400

    topic = str(payload.get("topic") or "").strip() or None
    status = str(payload.get("status") or "").strip().lower() or None
    if status and status not in MISTAKE_STATUSES:
        return jsonify({"error": "Invalid status filter."}), 400
    repeated_only = bool(payload.get("repeated_only", False))
    try:
        limit = max(1, min(25, int(payload.get("limit", 10))))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid limit parameter."}), 400

    try:
        sessions = start_batch_retry_sessions(
            current_user.id,
            subject_id=subject_id,
            topic=topic,
            status=status,
            repeated_only=repeated_only,
            limit=limit,
        )
        db.session.commit()
        return (
            jsonify(
                {
                    "sessions": [s.to_public_dict() for s in sessions],
                    "total_queued": len(sessions),
                }
            ),
            201 if sessions else 200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to start batch retry session."}), 500


@mistakes_bp.route("/retry/<string:session_id>/submit", methods=["POST"])
@login_required
def retry_submit(session_id: str):
    """Submit an answer for an active retry session (authoritative server grading)."""
    session = MistakeRetrySession.query.filter_by(
        id=session_id, user_id=current_user.id
    ).first()
    if session is None:
        return jsonify({"error": "Retry session not found."}), 404
    if session.status != "active":
        return jsonify({"error": "Retry session has already been submitted."}), 409

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    selected_slot = payload.get("selected_slot")
    if not isinstance(selected_slot, int) or isinstance(selected_slot, bool):
        return jsonify({"error": "selected_slot must be an integer."}), 400

    try:
        result = submit_retry_session(session, selected_slot)
        db.session.commit()
        return jsonify({"result": result, "summary": get_mistake_summary(current_user.id)}), 200
    except RetryAlreadySubmittedError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 409
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to submit retry answer."}), 500


@mistakes_bp.route("/<int:mistake_id>/reopen", methods=["POST"])
@login_required
def reopen(mistake_id: int):
    """Reopen a resolved mistake for additional practice."""
    mistake = _get_owned_mistake(mistake_id)
    if mistake is None:
        return jsonify({"error": "Mistake record not found."}), 404
    try:
        updated = reopen_mistake(mistake)
        db.session.commit()
        return jsonify({"mistake": updated.to_dict(include_occurrences=True), "summary": get_mistake_summary(current_user.id)}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to reopen mistake."}), 500


@mistakes_bp.route("/<int:mistake_id>/flashcard", methods=["POST"])
@login_required
def to_flashcard(mistake_id: int):
    """Convert a mistake to a Smart Revision card (duplicate-safe)."""
    mistake = _get_owned_mistake(mistake_id)
    if mistake is None:
        return jsonify({"error": "Mistake record not found."}), 404
    try:
        card, created = convert_mistake_to_flashcard(mistake)
        db.session.commit()
        return (
            jsonify(
                {
                    "card": card.to_dict(),
                    "created": created,
                    "message": (
                        "Added to Smart Revision."
                        if created
                        else "Already linked to a Smart Revision card."
                    ),
                }
            ),
            201 if created else 200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to create Smart Revision card."}), 500
