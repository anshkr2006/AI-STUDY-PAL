"""Protected REST APIs for centralized AI/NLP semantic search and RAG."""

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.extensions import limiter
from app.models.document import StudyDocument
from app.models.subject import Subject
from app.services.ai_service import (
    answer_with_rag,
    get_ai_provider_status,
    semantic_search_pages,
)

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/status", methods=["GET"])
@login_required
def ai_status():
    """Return configured AI provider status without exposing keys."""
    return jsonify(get_ai_provider_status()), 200


@ai_bp.route("/ask", methods=["POST"])
@login_required
@limiter.limit("15 per minute")
def ask_study_assistant():
    """Run semantic search / RAG over a subject's uploaded materials."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    query = str(payload.get("query") or "").strip()
    use_external_ai = payload.get("use_external_ai", False)
    external_consent = payload.get("external_consent", False)
    if type(use_external_ai) is not bool or type(external_consent) is not bool:
        return jsonify({"error": "use_external_ai and external_consent must be booleans."}), 400
    if use_external_ai and not (external_consent and current_user.external_ai_consent):
        return jsonify({"error": "Saved and explicit request consent are required for external AI."}), 403

    if not isinstance(subject_id, int) or not query:
        return jsonify({"error": "subject_id and query are required."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    docs = StudyDocument.query.filter_by(
        user_id=current_user.id, subject_id=subject.id
    ).all()
    pages = [
        {
            "document_id": d.id,
            "document_title": d.title,
            "page_number": p.page_number,
            "text_content": p.text_content,
        }
        for d in docs
        for p in d.pages
    ]

    try:
        result = answer_with_rag(
            subject_id=subject.id,
            query=query,
            pages=pages,
            use_external_ai=use_external_ai,
            external_consent=external_consent,
        )
        return jsonify(result), 200
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403


@ai_bp.route("/search", methods=["POST"])
@login_required
def search_materials():
    """Run local semantic search across a subject's uploaded materials."""
    payload = request.get_json(silent=True) or {}
    subject_id = payload.get("subject_id")
    query = str(payload.get("query") or "").strip()
    if not isinstance(subject_id, int) or not query:
        return jsonify({"error": "subject_id and query are required."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    docs = StudyDocument.query.filter_by(
        user_id=current_user.id, subject_id=subject.id
    ).all()
    pages = [
        {
            "document_id": d.id,
            "document_title": d.title,
            "page_number": p.page_number,
            "text_content": p.text_content,
        }
        for d in docs
        for p in d.pages
    ]
    return jsonify({"results": semantic_search_pages(query, pages)}), 200
