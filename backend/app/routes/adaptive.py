"""Protected REST API for Phase 8C — Adaptive Learning Engine."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.adaptive import ADAPTIVE_DIFFICULTIES, AdaptiveSession
from app.models.subject import Subject
from app.services.adaptive_learning import (
    AdaptiveItemAlreadySubmittedError,
    build_topic_learning_profiles,
    compose_adaptive_session_plan,
    create_adaptive_session,
    submit_adaptive_answer,
)

adaptive_bp = Blueprint("adaptive", __name__)


def _parse_subject_id(raw) -> int | None:
    if raw in (None, ""):
        return None
    return int(raw)


def _validate_owned_subject(subject_id: int | None) -> bool:
    if subject_id is None:
        return True
    return Subject.query.filter_by(id=subject_id, user_id=current_user.id).first() is not None


@adaptive_bp.route("/profiles", methods=["GET"])
@login_required
def get_profiles():
    """Return full per-topic learning profiles with explainable priority breakdowns."""
    try:
        subject_id = _parse_subject_id(request.args.get("subject_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid subject_id filter."}), 400
    if not _validate_owned_subject(subject_id):
        return jsonify({"error": "Subject not found."}), 404
    return jsonify(build_topic_learning_profiles(current_user.id, subject_id=subject_id)), 200


@adaptive_bp.route("/recommendations", methods=["GET"])
@login_required
def get_recommendations():
    """Return ranked adaptive topic recommendations and any resumable session."""
    try:
        subject_id = _parse_subject_id(request.args.get("subject_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid subject_id filter."}), 400
    if not _validate_owned_subject(subject_id):
        return jsonify({"error": "Subject not found."}), 404

    data = build_topic_learning_profiles(current_user.id, subject_id=subject_id)
    active = (
        AdaptiveSession.query.filter_by(user_id=current_user.id, status="in_progress")
        .order_by(AdaptiveSession.created_at.desc())
        .first()
    )
    return (
        jsonify(
            {
                "recommendations": data["profiles"],
                "weights": data["weights"],
                "stale_days_threshold": data["stale_days_threshold"],
                "active_session": active.to_summary_dict() if active else None,
            }
        ),
        200,
    )


@adaptive_bp.route("/preview", methods=["POST"])
@login_required
def preview_session():
    """Preview adaptive session composition without persisting or leaking answers."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    try:
        subject_id = _parse_subject_id(payload.get("subject_id"))
        count = max(1, min(20, int(payload.get("question_count", 10))))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid session preview parameters."}), 400
    if not _validate_owned_subject(subject_id):
        return jsonify({"error": "Subject not found."}), 404

    diff = str(payload.get("difficulty") or "").strip().lower() or None
    if diff and diff not in ADAPTIVE_DIFFICULTIES:
        return jsonify({"error": "difficulty must be easy, medium, or hard."}), 400

    plan = compose_adaptive_session_plan(
        current_user.id,
        subject_id=subject_id,
        requested_count=count,
        focus_topic=str(payload.get("focus_topic") or "").strip() or None,
        difficulty_override=diff,
    )
    # Never leak questions' answers in preview
    return (
        jsonify(
            {
                "preview": {
                    "requested_count": plan["requested_count"],
                    "actual_count": plan["actual_count"],
                    "bank_selected": plan["bank_selected"],
                    "pdf_notes_available": plan["pdf_notes_available"],
                    "recommended_difficulty": plan["recommended_difficulty"],
                    "recommended_topics": plan["recommended_topics"],
                    "insufficient_evidence": plan["insufficient_evidence"],
                    "message": plan["message"],
                }
            }
        ),
        200,
    )


@adaptive_bp.route("/sessions", methods=["POST"])
@login_required
def start_session():
    """Create and persist a new server-controlled adaptive practice session."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    try:
        subject_id = _parse_subject_id(payload.get("subject_id"))
        count = max(1, min(20, int(payload.get("question_count", 10))))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid session configuration parameters."}), 400
    if not _validate_owned_subject(subject_id):
        return jsonify({"error": "Subject not found."}), 404

    diff = str(payload.get("difficulty") or "").strip().lower() or None
    if diff and diff not in ADAPTIVE_DIFFICULTIES:
        return jsonify({"error": "difficulty must be easy, medium, or hard."}), 400

    try:
        session = create_adaptive_session(
            current_user.id,
            subject_id=subject_id,
            requested_count=count,
            focus_topic=str(payload.get("focus_topic") or "").strip() or None,
            difficulty_override=diff,
        )
        db.session.commit()
        return jsonify({"session": session.to_detail_dict()}), 201
    except ValueError as exc:
        db.session.rollback()
        msg = str(exc)
        status_code = 422 if "No validated questions" in msg or "not contain enough" in msg else 400
        return jsonify({"error": msg}), status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to start adaptive session."}), 500


@adaptive_bp.route("/sessions", methods=["GET"])
@login_required
def list_sessions():
    """List the authenticated user's adaptive session history."""
    sessions = (
        AdaptiveSession.query.filter_by(user_id=current_user.id)
        .order_by(AdaptiveSession.created_at.desc())
        .limit(30)
        .all()
    )
    active = next((s for s in sessions if s.status == "in_progress"), None)
    return (
        jsonify(
            {
                "sessions": [s.to_summary_dict() for s in sessions],
                "active_session": active.to_summary_dict() if active else None,
            }
        ),
        200,
    )


@adaptive_bp.route("/sessions/<string:session_id>", methods=["GET"])
@login_required
def get_session(session_id: str):
    """Fetch/resume an adaptive session (unanswered items hide answers & explanations)."""
    session = AdaptiveSession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if session is None:
        return jsonify({"error": "Adaptive session not found."}), 404
    return jsonify({"session": session.to_detail_dict()}), 200


@adaptive_bp.route("/sessions/<string:session_id>/submit", methods=["POST"])
@login_required
def submit_answer(session_id: str):
    """Submit an answer for a single adaptive session item (concurrency-safe)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    item_id = payload.get("item_id")
    selected_index = payload.get("selected_index")
    if not isinstance(item_id, int) or isinstance(item_id, bool):
        return jsonify({"error": "item_id must be an integer."}), 400
    if not isinstance(selected_index, int) or isinstance(selected_index, bool):
        return jsonify({"error": "selected_index must be an integer."}), 400

    try:
        res = submit_adaptive_answer(
            user_id=current_user.id,
            session_id=session_id,
            item_id=item_id,
            selected_index=selected_index,
        )
        db.session.commit()
        return jsonify({"result": res}), 200
    except LookupError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 404
    except AdaptiveItemAlreadySubmittedError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 409
    except ValueError as exc:
        db.session.rollback()
        msg = str(exc)
        status_code = 422 if "No validated questions" in msg or "not contain enough" in msg else 400
        return jsonify({"error": msg}), status_code
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Unable to submit answer."}), 500


@adaptive_bp.route("/sessions/<string:session_id>/abandon", methods=["POST"])
@login_required
def abandon_session(session_id: str):
    """Abandon an incomplete adaptive session without counting it as a failed quiz."""
    session = AdaptiveSession.query.filter_by(id=session_id, user_id=current_user.id).first()
    if session is None:
        return jsonify({"error": "Adaptive session not found."}), 404
    if session.status == "completed":
        return jsonify({"error": "Cannot abandon a completed session."}), 409
    session.status = "abandoned"
    db.session.commit()
    return jsonify({"session": session.to_summary_dict()}), 200
