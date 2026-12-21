"""Protected REST API for Phase 8D — Intelligent Exam Priority Engine."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.models.subject import Subject
from app.services.exam_priority_engine import (
    build_time_budget_preview,
    compute_exam_priorities,
)

exam_priority_bp = Blueprint("exam_priority", __name__)


def _parse_params(src: dict) -> tuple[dict, str | None]:
    subject_id = None
    raw_sid = src.get("subject_id")
    if raw_sid not in (None, ""):
        try:
            subject_id = int(raw_sid)
        except (TypeError, ValueError):
            return {}, "Invalid subject_id."
        if Subject.query.filter_by(id=subject_id, user_id=current_user.id).first() is None:
            return {}, "NOT_FOUND"

    exam_date_str = str(src.get("exam_date") or "").strip() or None
    if exam_date_str:
        try:
            date.fromisoformat(exam_date_str)
        except ValueError:
            return {}, "exam_date must be in YYYY-MM-DD format."

    try:
        daily_hours = float(src.get("daily_hours", 3.0))
    except (TypeError, ValueError):
        return {}, "daily_hours must be a valid number."
    if daily_hours < 0 or daily_hours > 24:
        return {}, "daily_hours must be between 0 and 24."

    try:
        revision_reserve = float(src.get("revision_reserve_hours", 0.0))
    except (TypeError, ValueError):
        return {}, "revision_reserve_hours must be a valid number."
    if revision_reserve < 0 or revision_reserve > 200:
        return {}, "revision_reserve_hours must be non-negative."

    total_marks = None
    if src.get("total_marks") not in (None, ""):
        try:
            total_marks = float(src.get("total_marks"))
        except (TypeError, ValueError):
            return {}, "total_marks must be a valid number."
        if total_marks <= 0:
            return {}, "total_marks must be greater than 0."

    target_marks = None
    if src.get("target_marks") not in (None, ""):
        try:
            target_marks = float(src.get("target_marks"))
        except (TypeError, ValueError):
            return {}, "target_marks must be a valid number."
        if target_marks < 0:
            return {}, "target_marks cannot be negative."
        if total_marks is not None and target_marks > total_marks:
            return {}, "target_marks cannot exceed total_marks."

    survival_mode = bool(src.get("survival_mode", False))
    return {
        "subject_id": subject_id,
        "exam_date_str": exam_date_str,
        "daily_hours": daily_hours,
        "revision_reserve_hours": revision_reserve,
        "total_marks": total_marks,
        "target_marks": target_marks,
        "survival_mode": survival_mode,
    }, None


@exam_priority_bp.route("/overview", methods=["GET"])
@login_required
def overview():
    """Return exam context, priority summary counts, and top ranked topics."""
    params, err = _parse_params(request.args)
    if err == "NOT_FOUND":
        return jsonify({"error": "Subject not found."}), 404
    if err:
        return jsonify({"error": err}), 400
    data = compute_exam_priorities(current_user.id, **params)
    return jsonify(data), 200


@exam_priority_bp.route("/topics", methods=["GET"])
@login_required
def list_topics():
    """Return filtered and sorted exam-priority topics."""
    params, err = _parse_params(request.args)
    if err == "NOT_FOUND":
        return jsonify({"error": "Subject not found."}), 404
    if err:
        return jsonify({"error": err}), 400

    data = compute_exam_priorities(current_user.id, **params)
    items = list(data["topics"])

    priority_filter = request.args.get("priority", "").strip().lower()
    if priority_filter:
        items = [t for t in items if t["priority_tier"] == priority_filter]

    mastery_filter = request.args.get("mastery", "").strip().lower()
    if mastery_filter:
        items = [t for t in items if t["mastery_status"] == mastery_filter]

    if request.args.get("repeated_pyq", "").strip().lower() in ("1", "true", "yes"):
        items = [t for t in items if t["pyq_evidence"]["distinct_papers_count"] >= 2]

    search = request.args.get("search", "").strip().lower()
    if search:
        items = [
            t for t in items
            if search in t["canonical_topic"].lower()
            or search in (t["subject_name"] or "").lower()
            or search in (t["unit_name"] or "").lower()
        ]

    sort = request.args.get("sort", "priority").strip().lower()
    if sort == "duration":
        items.sort(key=lambda t: (t["estimated_minutes"], -t["priority_score"]))

    return jsonify({**data, "topics": items}), 200


@exam_priority_bp.route("/preview", methods=["POST"])
@login_required
def preview_plan():
    """Read-only time-budgeted preparation preview (never writes to the database)."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400
    params, err = _parse_params(payload)
    if err == "NOT_FOUND":
        return jsonify({"error": "Subject not found."}), 404
    if err:
        return jsonify({"error": err}), 400
    data = compute_exam_priorities(current_user.id, **params)
    return jsonify({"preview": build_time_budget_preview(data), "summary": data["summary"]}), 200
