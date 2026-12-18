"""Protected REST APIs for Adaptive Weakness Detection & Prerequisite Graphs."""

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models.prerequisite import TopicPrerequisite
from app.models.quiz import QuizAttempt
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis
from app.services.weakness_engine import compute_topic_mastery_and_weaknesses

weakness_bp = Blueprint("weakness", __name__)


@weakness_bp.route("/subjects/<int:subject_id>/analysis", methods=["GET"])
@login_required
def get_subject_weakness_analysis(subject_id: int):
    """Return topic mastery, untested vs weak topics, and NetworkX diagnostic recommendations."""
    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    latest_syllabus = (
        SyllabusAnalysis.query.filter_by(
            user_id=current_user.id, subject_id=subject.id
        )
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .first()
    )
    known_topics = (
        [t.topic_name for t in latest_syllabus.topics] if latest_syllabus else []
    )

    attempts = QuizAttempt.query.filter_by(
        user_id=current_user.id, subject_id=subject.id, status="submitted"
    ).all()
    attempt_dicts = [
        {
            "id": a.id,
            "topic_name": a.topic_name,
            "difficulty": a.difficulty,
            "total_questions": a.total_questions,
            "correct_count": a.correct_count,
            "score_percent": a.score_percent,
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "created_at": a.created_at.isoformat(),
        }
        for a in attempts
    ]

    edges = TopicPrerequisite.query.filter_by(
        user_id=current_user.id, subject_id=subject.id
    ).all()
    edge_dicts = [e.to_dict() for e in edges]

    report = compute_topic_mastery_and_weaknesses(
        known_topics=known_topics,
        submitted_attempts=attempt_dicts,
        prerequisite_edges=edge_dicts,
    )
    return (
        jsonify(
            {
                "subject_id": subject.id,
                "subject_name": subject.name,
                "prerequisites": edge_dicts,
                **report,
            }
        ),
        200,
    )


@weakness_bp.route("/prerequisites", methods=["POST"])
@login_required
def add_prerequisite():
    """Add a directed prerequisite relationship (prerequisite_topic -> topic_name)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    prerequisite_topic = str(payload.get("prerequisite_topic") or "").strip()

    if not isinstance(subject_id, int) or not topic_name or not prerequisite_topic:
        return (
            jsonify(
                {
                    "error": "subject_id, topic_name, and prerequisite_topic are required."
                }
            ),
            400,
        )
    if topic_name.lower() == prerequisite_topic.lower():
        return jsonify({"error": "A topic cannot be a prerequisite of itself."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    try:
        edge = TopicPrerequisite(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            prerequisite_topic=prerequisite_topic,
        )
        db.session.add(edge)
        db.session.commit()
        return jsonify({"message": "Prerequisite added.", "prerequisite": edge.to_dict()}), 201
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "This prerequisite relationship already exists."}), 409
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving prerequisite."}), 500


@weakness_bp.route("/prerequisites/<int:prereq_id>", methods=["DELETE"])
@login_required
def delete_prerequisite(prereq_id: int):
    """Delete an owned prerequisite edge."""
    edge = TopicPrerequisite.query.filter_by(
        id=prereq_id, user_id=current_user.id
    ).first()
    if edge is None:
        return jsonify({"error": "Prerequisite not found."}), 404
    try:
        db.session.delete(edge)
        db.session.commit()
        return jsonify({"message": "Prerequisite deleted."}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting prerequisite."}), 500
