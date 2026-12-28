"""Protected REST APIs for Previous Year Question Paper (PYQ) Analysis."""

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis
from app.services.pyq_analyzer import (
    analyze_pyq_questions,
    extract_questions_from_document,
)

pyq_bp = Blueprint("pyq", __name__)


@pyq_bp.route("/analyze", methods=["POST"])
@login_required
def analyze_pyqs():
    """Analyze one or more PYQ PDFs for a subject and persist results."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "pyq_analyses")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    document_ids = payload.get("document_ids")

    if not isinstance(subject_id, int):
        return jsonify({"error": "subject_id is required."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    if not isinstance(document_ids, list) or not document_ids or not all(
        isinstance(i, int) for i in document_ids
    ):
        return jsonify({"error": "Select at least one PYQ document."}), 400

    docs = StudyDocument.query.filter(
        StudyDocument.id.in_(document_ids),
        StudyDocument.user_id == current_user.id,
        StudyDocument.subject_id == subject.id,
    ).all()
    if len(docs) != len(set(document_ids)):
        return jsonify({"error": "One or more selected documents were not found."}), 404

    # Use latest syllabus analysis topics for this subject if available
    latest_syllabus = (
        SyllabusAnalysis.query.filter_by(
            user_id=current_user.id, subject_id=subject.id
        )
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .first()
    )
    syllabus_topics = (
        [
            {"unit_name": t.unit_name, "topic_name": t.topic_name}
            for t in latest_syllabus.topics
        ]
        if latest_syllabus
        else []
    )

    all_extracted: list[dict[str, object]] = []
    for doc in docs:
        pages = [p.to_dict() for p in doc.pages]
        all_extracted.extend(
            extract_questions_from_document(doc.id, doc.title, pages)
        )

    if not all_extracted:
        return (
            jsonify(
                {
                    "error": "No exam questions could be extracted from the selected PDFs."
                }
            ),
            400,
        )

    enriched_questions, repeat_groups_count = analyze_pyq_questions(
        all_extracted, syllabus_topics
    )

    try:
        analysis = PyqAnalysis(
            user_id=current_user.id,
            subject_id=subject.id,
            document_ids=sorted(set(document_ids)),
            total_questions=len(enriched_questions),
            repeated_groups_count=repeat_groups_count,
        )
        db.session.add(analysis)
        db.session.flush()

        for q in enriched_questions:
            db.session.add(
                PyqQuestion(
                    analysis_id=analysis.id,
                    document_id=q["document_id"],
                    document_title=q["document_title"],
                    page_number=q["page_number"],
                    exam_year=q["exam_year"],
                    marks=q["marks"],
                    question_text=q["question_text"],
                    unit_name=q["unit_name"],
                    topic_name=q["topic_name"],
                    repeat_group_id=q["repeat_group_id"],
                )
            )

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "PYQ analysis completed successfully.",
                    "analysis": analysis.to_dict(include_questions=True),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving PYQ analysis."}), 500


@pyq_bp.route("/analyses", methods=["GET"])
@login_required
def list_pyq_analyses():
    """List saved PYQ analyses for the authenticated user."""
    query = PyqAnalysis.query.filter_by(user_id=current_user.id)
    subject_id_raw = request.args.get("subject_id", "").strip()
    if subject_id_raw:
        try:
            query = query.filter_by(subject_id=int(subject_id_raw))
        except ValueError:
            return jsonify({"error": "Invalid subject_id filter."}), 400

    analyses = query.order_by(
        PyqAnalysis.created_at.desc(), PyqAnalysis.id.desc()
    ).all()
    return (
        jsonify({"analyses": [a.to_dict(include_questions=False) for a in analyses]}),
        200,
    )


@pyq_bp.route("/analyses/<int:analysis_id>", methods=["GET"])
@login_required
def get_pyq_analysis(analysis_id: int):
    """Fetch a single PYQ analysis with full analytics and extracted questions."""
    analysis = PyqAnalysis.query.filter_by(
        id=analysis_id, user_id=current_user.id
    ).first()
    if analysis is None:
        return jsonify({"error": "PYQ analysis not found."}), 404
    return jsonify({"analysis": analysis.to_dict(include_questions=True)}), 200


@pyq_bp.route("/questions/<int:question_id>", methods=["PATCH"])
@login_required
def update_pyq_question(question_id: int):
    """Allow the user to correct an extracted question's text, year, marks, or topic."""
    question = (
        PyqQuestion.query.join(PyqAnalysis)
        .filter(PyqQuestion.id == question_id, PyqAnalysis.user_id == current_user.id)
        .first()
    )
    if question is None:
        return jsonify({"error": "Question not found."}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    if "question_text" in payload:
        qt = payload["question_text"]
        if not isinstance(qt, str) or not qt.strip():
            return jsonify({"error": "question_text must be a non-empty string."}), 400
        question.question_text = qt.strip()

    if "exam_year" in payload:
        yr = payload["exam_year"]
        if yr is None or yr == "":
            question.exam_year = None
        else:
            try:
                question.exam_year = int(yr)
            except (TypeError, ValueError):
                return jsonify({"error": "exam_year must be an integer."}), 400

    if "marks" in payload:
        mk = payload["marks"]
        if mk is None or mk == "":
            question.marks = None
        else:
            try:
                val = float(mk)
                if val < 0:
                    return jsonify({"error": "marks cannot be negative."}), 400
                question.marks = val
            except (TypeError, ValueError):
                return jsonify({"error": "marks must be a number."}), 400

    if "topic_name" in payload and isinstance(payload["topic_name"], str):
        question.topic_name = payload["topic_name"].strip() or "Unclassified"

    if "unit_name" in payload and isinstance(payload["unit_name"], str):
        question.unit_name = payload["unit_name"].strip() or "General"

    try:
        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Question updated successfully.",
                    "question": question.to_dict(),
                    "analysis": question.analysis.to_dict(include_questions=True),
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while updating question."}), 500


@pyq_bp.route("/analyses/<int:analysis_id>", methods=["DELETE"])
@login_required
def delete_pyq_analysis(analysis_id: int):
    """Delete a saved PYQ analysis."""
    analysis = PyqAnalysis.query.filter_by(
        id=analysis_id, user_id=current_user.id
    ).first()
    if analysis is None:
        return jsonify({"error": "PYQ analysis not found."}), 404
    try:
        db.session.delete(analysis)
        db.session.commit()
        return jsonify({"message": "PYQ analysis deleted successfully."}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting analysis."}), 500
