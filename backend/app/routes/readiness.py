"""Protected Read-Only REST API for Phase 8F.1 — Exam Readiness Evidence."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.services.readiness_engine import compute_subject_readiness

readiness_bp = Blueprint("readiness", __name__)


@readiness_bp.route("/overview", methods=["GET"])
@login_required
def get_readiness_overview():
    """Return read-only academic evidence summary for one explicit owned subject."""
    raw_values = request.args.getlist("subject_id")
    if not raw_values:
        return jsonify({"error": "subject_id query parameter is required."}), 400
    if len(raw_values) > 1:
        return jsonify({"error": "Duplicate subject_id parameters are not allowed."}), 400

    raw_sid = (raw_values[0] or "").strip()
    if not raw_sid:
        return jsonify({"error": "subject_id query parameter is required."}), 400

    try:
        subject_id = int(raw_sid)
    except ValueError:
        return jsonify({"error": "subject_id must be a positive integer."}), 400

    if subject_id <= 0:
        return jsonify({"error": "subject_id must be a positive integer."}), 400

    payload = compute_subject_readiness(current_user.id, subject_id)
    if payload is None:
        return jsonify({"error": "Subject not found."}), 404

    return jsonify(payload), 200
