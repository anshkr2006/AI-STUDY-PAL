"""Protected REST APIs for Smart Revision System (SM-2 & Flashcards)."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.models.revision import RevisionCard, RevisionLog
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.sm2 import (
    apply_sm2,
    generate_flashcards_from_pages,
    generate_flashcards_with_gemini,
)
from app.services.topic_matcher import resolve_topic_name

revision_bp = Blueprint("revision", __name__)


@revision_bp.route("/queue", methods=["GET"])
@login_required
def get_revision_queue():
    """Return today's due cards, upcoming schedule, and revision history."""
    today = datetime.now(timezone.utc).date()
    cards = (
        RevisionCard.query.filter_by(user_id=current_user.id)
        .order_by(RevisionCard.next_review_date.asc(), RevisionCard.id.asc())
        .all()
    )
    due_today = [c.to_dict() for c in cards if c.next_review_date <= today]
    upcoming = [c.to_dict() for c in cards if c.next_review_date > today]

    logs = (
        RevisionLog.query.filter_by(user_id=current_user.id)
        .order_by(RevisionLog.reviewed_at.desc())
        .limit(20)
        .all()
    )
    return (
        jsonify(
            {
                "due_today": due_today,
                "upcoming": upcoming,
                "total_cards": len(cards),
                "history": [log.to_dict() for log in logs],
            }
        ),
        200,
    )


@revision_bp.route("/cards", methods=["POST"])
@login_required
def create_card():
    """Create a manual revision flashcard."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "revision_cards")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    front = str(payload.get("front_prompt") or "").strip()
    back = str(payload.get("back_answer") or "").strip()

    if not isinstance(subject_id, int) or not topic_name or not front or not back:
        return (
            jsonify(
                {
                    "error": "subject_id, topic_name, front_prompt, and back_answer are required."
                }
            ),
            400,
        )

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    try:
        card = RevisionCard(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            front_prompt=front,
            back_answer=back,
        )
        db.session.add(card)
        db.session.commit()
        return jsonify({"message": "Flashcard created.", "card": card.to_dict()}), 201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while creating flashcard."}), 500


@revision_bp.route("/cards/generate", methods=["POST"])
@login_required
def generate_cards():
    """Generate flashcards from uploaded study materials for a subject & topic."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "revision_cards")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True) or {}
    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    count = payload.get("count", 3)

    if not isinstance(subject_id, int) or not topic_name:
        return jsonify({"error": "subject_id and topic_name are required."}), 400
    if not isinstance(count, int) or not (1 <= count <= 10):
        return jsonify({"error": "count must be between 1 and 10."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    latest_syl = (
        SyllabusAnalysis.query.filter_by(user_id=current_user.id, subject_id=subject.id)
        .order_by(SyllabusAnalysis.created_at.desc())
        .first()
    )
    if latest_syl is not None:
        canon = [{"id": t.id, "topic_name": t.topic_name} for t in SyllabusTopic.query.filter_by(analysis_id=latest_syl.id).all()]
        match = resolve_topic_name(topic_name, canon)
        if match["status"] in ("exact", "matched") and match["canonical_name"]:
            topic_name = str(match["canonical_name"])

    existing_prompts = [
        c.front_prompt
        for c in RevisionCard.query.filter_by(user_id=current_user.id, subject_id=subject.id).all()
    ]

    docs = StudyDocument.query.filter_by(
        user_id=current_user.id, subject_id=subject.id
    ).all()
    pages = [
        {
            "document_id": d.id,
            "document_title": d.title,
            "category": d.category,
            "page_number": p.page_number,
            "text_content": p.text_content,
        }
        for d in docs
        for p in d.pages
    ]

    use_external_ai = bool(payload.get("use_external_ai", False))
    external_consent = bool(payload.get("external_consent", False))
    generated = []
    if use_external_ai and pages:
        evidence_text = "\n\n".join(str(p.get("text_content") or "")[:900] for p in pages[:5])
        generated = generate_flashcards_with_gemini(
            user_id=current_user.id,
            user_saved_consent=bool(current_user.external_ai_consent),
            topic_name=topic_name,
            count=count,
            evidence_text=evidence_text,
            existing_prompts=existing_prompts,
            external_consent=external_consent,
        )
    if not generated:
        generated = generate_flashcards_from_pages(
            topic_name, count, pages, existing_prompts=existing_prompts
        )
    if not generated:
        return (
            jsonify(
                {
                    "error": "No study material text found for this subject to generate flashcards."
                }
            ),
            400,
        )

    try:
        created = []
        for g in generated:
            card = RevisionCard(
                user_id=current_user.id,
                subject_id=subject.id,
                topic_name=g["topic_name"],
                front_prompt=g["front_prompt"],
                back_answer=g["back_answer"],
                source_reference=g["source_reference"],
            )
            db.session.add(card)
            db.session.flush()
            created.append(card.to_dict())
        db.session.commit()
        return jsonify({"message": f"Generated {len(created)} flashcards.", "cards": created}), 201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while generating flashcards."}), 500


@revision_bp.route("/cards/<int:card_id>/review", methods=["POST"])
@login_required
def review_card(card_id: int):
    """Record a recall review using SM-2 quality rating (0-5)."""
    card = RevisionCard.query.filter_by(id=card_id, user_id=current_user.id).first()
    if card is None:
        return jsonify({"error": "Flashcard not found."}), 404

    payload = request.get_json(silent=True) or {}
    quality = payload.get("quality")
    if not isinstance(quality, int) or not (0 <= quality <= 5):
        return jsonify({"error": "quality must be an integer between 0 and 5."}), 400

    now = datetime.now(timezone.utc)
    new_reps, new_interval, new_ef, next_date = apply_sm2(
        repetitions=card.repetitions,
        interval_days=card.interval_days,
        ease_factor=card.ease_factor,
        quality=quality,
        review_date=now.date(),
    )

    card.repetitions = new_reps
    card.interval_days = new_interval
    card.ease_factor = new_ef
    card.next_review_date = next_date
    card.last_reviewed_at = now

    db.session.add(
        RevisionLog(
            card_id=card.id,
            user_id=current_user.id,
            quality=quality,
            new_interval_days=new_interval,
            reviewed_at=now,
        )
    )

    try:
        db.session.commit()
        return jsonify({"message": "Review recorded.", "card": card.to_dict()}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving review."}), 500


@revision_bp.route("/cards/<int:card_id>", methods=["DELETE"])
@login_required
def delete_card(card_id: int):
    """Delete an owned flashcard."""
    card = RevisionCard.query.filter_by(id=card_id, user_id=current_user.id).first()
    if card is None:
        return jsonify({"error": "Flashcard not found."}), 404
    try:
        db.session.delete(card)
        db.session.commit()
        return jsonify({"message": "Flashcard deleted."}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting flashcard."}), 500
