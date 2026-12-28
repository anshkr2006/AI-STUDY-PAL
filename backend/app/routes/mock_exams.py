"""Protected REST API for Phase 8E — Intelligent Mock Exam Simulator."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models.mock_exam import MockExam, MockExamAttempt
from app.models.subject import Subject
from app.services.mock_exam_engine import (
    MockExamExpiredError,
    MockExamValidationError,
    analyze_university_pattern,
    check_and_finalize_if_expired,
    create_and_start_mock_exam,
    finalize_attempt,
    preview_mock_exam,
    save_attempt_response,
    serialize_attempt_detail,
)

mock_exams_bp = Blueprint("mock_exams", __name__)


def _owned_subject(subject_id_raw) -> Subject | None:
    try:
        sid = int(subject_id_raw)
    except (TypeError, ValueError):
        return None
    return Subject.query.filter_by(id=sid, user_id=current_user.id).first()


@mock_exams_bp.route("", methods=["GET"])
@login_required
def list_mock_exams():
    """List user's mock exams and active attempt summary (lazy expiry check applied)."""
    exams = (
        MockExam.query.filter_by(user_id=current_user.id)
        .order_by(MockExam.created_at.desc())
        .limit(30)
        .all()
    )
    active_attempt = (
        MockExamAttempt.query.filter_by(user_id=current_user.id, status="in_progress")
        .order_by(MockExamAttempt.started_at.desc())
        .first()
    )
    if active_attempt is not None:
        active_attempt = check_and_finalize_if_expired(active_attempt)
        if active_attempt.status != "in_progress":
            active_attempt = None
    return jsonify(
        {
            "exams": [e.to_summary_dict() for e in exams],
            "active_attempt": active_attempt.to_summary_dict() if active_attempt else None,
        }
    ), 200


@mock_exams_bp.route("/pattern", methods=["GET"])
@login_required
def get_pattern_evidence():
    subj = _owned_subject(request.args.get("subject_id"))
    if subj is None:
        return jsonify({"error": "Subject not found."}), 404
    return jsonify({"pattern": analyze_university_pattern(current_user.id, subj.id)}), 200


@mock_exams_bp.route("/preview", methods=["POST"])
@login_required
def preview_exam():
    payload = request.get_json(silent=True) or {}
    subj = _owned_subject(payload.get("subject_id"))
    if subj is None:
        return jsonify({"error": "Subject not found."}), 404
    try:
        res = preview_mock_exam(current_user.id, subj, payload)
        res.pop("_candidates", None)
        return jsonify({"preview": res}), 200
    except MockExamValidationError as exc:
        return jsonify({"error": str(exc)}), 400


@mock_exams_bp.route("/start", methods=["POST"])
@login_required
def start_exam():
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "mock_exam_attempts")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True) or {}
    subj = _owned_subject(payload.get("subject_id"))
    if subj is None:
        return jsonify({"error": "Subject not found."}), 404
    try:
        exam, attempt = create_and_start_mock_exam(current_user.id, subj, payload)
        return jsonify(serialize_attempt_detail(attempt)), 201
    except MockExamValidationError as exc:
        return jsonify({"error": str(exc)}), 400


@mock_exams_bp.route("/attempts/<attempt_id>", methods=["GET"])
@login_required
def get_attempt(attempt_id: str):
    attempt = MockExamAttempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if attempt is None:
        return jsonify({"error": "Mock exam attempt not found."}), 404
    attempt = check_and_finalize_if_expired(attempt)
    return jsonify(serialize_attempt_detail(attempt)), 200


@mock_exams_bp.route("/attempts/<attempt_id>/responses/<int:question_id>", methods=["PATCH"])
@login_required
def autosave_response(attempt_id: str, question_id: int):
    payload = request.get_json(silent=True) or {}
    try:
        resp, accepted = save_attempt_response(attempt_id, current_user.id, question_id, payload)
        return jsonify({"response": resp.to_active_dict(), "accepted": accepted}), 200
    except MockExamExpiredError as exc:
        return jsonify({"error": str(exc), "expired": True}), 409
    except MockExamValidationError as exc:
        msg = str(exc)
        if msg in ("NOT_FOUND", "QUESTION_NOT_FOUND"):
            return jsonify({"error": "Attempt or question not found."}), 404
        return jsonify({"error": msg}), 400


@mock_exams_bp.route("/attempts/<attempt_id>/submit", methods=["POST"])
@login_required
def submit_attempt(attempt_id: str):
    attempt = finalize_attempt(attempt_id, current_user.id, reason="submitted")
    if attempt is None:
        return jsonify({"error": "Mock exam attempt not found."}), 404
    return jsonify(serialize_attempt_detail(attempt)), 200


@mock_exams_bp.route("/attempts/<attempt_id>/abandon", methods=["POST"])
@login_required
def abandon_attempt(attempt_id: str):
    attempt = MockExamAttempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
    if attempt is None:
        return jsonify({"error": "Mock exam attempt not found."}), 404
    if attempt.status == "in_progress":
        attempt.status = "abandoned"
        db.session.commit()
    return jsonify({"attempt": attempt.to_summary_dict()}), 200
