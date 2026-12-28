"""Protected REST APIs for Syllabus vs Notes Gap Analyzer."""

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.nlp_service import extract_syllabus_units_and_topics
from app.services.syllabus_analyzer import analyze_topics_against_notes

syllabus_bp = Blueprint("syllabus", __name__)


@syllabus_bp.route("/extract", methods=["POST"])
@login_required
def extract_syllabus_topics():
    """Extract editable units and topics from an uploaded syllabus PDF."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    doc_id = payload.get("syllabus_document_id")
    if not isinstance(doc_id, int):
        return jsonify({"error": "syllabus_document_id must be an integer."}), 400

    doc = StudyDocument.query.filter_by(id=doc_id, user_id=current_user.id).first()
    if doc is None:
        return jsonify({"error": "Syllabus document not found."}), 404

    pages = [p.to_dict() for p in doc.pages]
    units = extract_syllabus_units_and_topics(pages)
    return (
        jsonify(
            {
                "syllabus_document_id": doc.id,
                "subject_id": doc.subject_id,
                "units": units,
            }
        ),
        200,
    )


@syllabus_bp.route("/analyze", methods=["POST"])
@login_required
def run_gap_analysis():
    """Run syllabus-vs-notes coverage analysis and persist results in PostgreSQL."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "syllabus_analyses")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    syllabus_doc_id = payload.get("syllabus_document_id")
    note_doc_ids = payload.get("note_document_ids")
    units = payload.get("units")

    if not isinstance(subject_id, int) or not isinstance(syllabus_doc_id, int):
        return jsonify({"error": "subject_id and syllabus_document_id are required."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    syllabus_doc = StudyDocument.query.filter_by(
        id=syllabus_doc_id, user_id=current_user.id, subject_id=subject.id
    ).first()
    if syllabus_doc is None:
        return jsonify({"error": "Syllabus document not found for this subject."}), 404

    if not isinstance(note_doc_ids, list) or not note_doc_ids or not all(
        isinstance(i, int) for i in note_doc_ids
    ):
        return jsonify({"error": "Select at least one note document."}), 400

    note_docs = StudyDocument.query.filter(
        StudyDocument.id.in_(note_doc_ids),
        StudyDocument.user_id == current_user.id,
        StudyDocument.subject_id == subject.id,
    ).all()
    if len(note_docs) != len(set(note_doc_ids)):
        return jsonify({"error": "One or more selected note documents were not found."}), 404

    if units is None:
        units = extract_syllabus_units_and_topics(
            [p.to_dict() for p in syllabus_doc.pages]
        )

    if not isinstance(units, list) or not units:
        return jsonify({"error": "Provide at least one unit with topics to analyze."}), 400

    note_pages = []
    for nd in note_docs:
        for page in nd.pages:
            note_pages.append(
                {
                    "document_id": nd.id,
                    "document_title": nd.title,
                    "page_number": page.page_number,
                    "text_content": page.text_content,
                }
            )

    result = analyze_topics_against_notes(units, note_pages)
    if result["total_topics"] == 0:
        return jsonify({"error": "No valid topics found to analyze."}), 400

    try:
        analysis = SyllabusAnalysis(
            user_id=current_user.id,
            subject_id=subject.id,
            syllabus_document_id=syllabus_doc.id,
            note_document_ids=sorted(set(note_doc_ids)),
            overall_coverage=result["overall_coverage"],
            covered_count=result["covered_count"],
            partial_count=result["partial_count"],
            missing_count=result["missing_count"],
            total_topics=result["total_topics"],
            method_used=result["method_used"],
        )
        db.session.add(analysis)
        db.session.flush()

        for t in result["topics"]:
            db.session.add(
                SyllabusTopic(
                    analysis_id=analysis.id,
                    unit_name=t["unit_name"],
                    unit_order=t["unit_order"],
                    topic_name=t["topic_name"],
                    status=t["status"],
                    coverage_score=t["coverage_score"],
                    matched_references=t["matched_references"],
                    recommendation=t["recommendation"],
                )
            )

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Gap analysis completed successfully.",
                    "analysis": analysis.to_dict(include_topics=True),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving analysis."}), 500


@syllabus_bp.route("/analyses", methods=["GET"])
@login_required
def list_analyses():
    """List saved syllabus analyses for the authenticated user."""
    query = SyllabusAnalysis.query.filter_by(user_id=current_user.id)
    subject_id_raw = request.args.get("subject_id", "").strip()
    if subject_id_raw:
        try:
            query = query.filter_by(subject_id=int(subject_id_raw))
        except ValueError:
            return jsonify({"error": "Invalid subject_id filter."}), 400

    analyses = query.order_by(
        SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc()
    ).all()
    return (
        jsonify({"analyses": [a.to_dict(include_topics=False) for a in analyses]}),
        200,
    )


@syllabus_bp.route("/analyses/<int:analysis_id>", methods=["GET"])
@login_required
def get_analysis(analysis_id: int):
    """Fetch a single saved syllabus analysis with full topic breakdown."""
    analysis = SyllabusAnalysis.query.filter_by(
        id=analysis_id, user_id=current_user.id
    ).first()
    if analysis is None:
        return jsonify({"error": "Analysis not found."}), 404
    return jsonify({"analysis": analysis.to_dict(include_topics=True)}), 200


@syllabus_bp.route("/analyses/<int:analysis_id>", methods=["DELETE"])
@login_required
def delete_analysis(analysis_id: int):
    """Delete a saved syllabus analysis."""
    analysis = SyllabusAnalysis.query.filter_by(
        id=analysis_id, user_id=current_user.id
    ).first()
    if analysis is None:
        return jsonify({"error": "Analysis not found."}), 404
    try:
        db.session.delete(analysis)
        db.session.commit()
        return jsonify({"message": "Analysis deleted successfully."}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting analysis."}), 500
