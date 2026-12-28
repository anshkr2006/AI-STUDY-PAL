"""Protected REST APIs for the AI Viva Simulator."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.models.prerequisite import TopicPrerequisite
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.viva import VivaSession, VivaTurn
from app.services.topic_matcher import resolve_topic_name
from app.services.academic_answer_evaluator import evaluate_academic_answer
from app.services.viva_engine import (
    evaluate_viva_with_gemini,
    generate_viva_question,
)

viva_bp = Blueprint("viva", __name__)


def _subject_pages(subject_id: int) -> list[dict[str, object]]:
    docs = StudyDocument.query.filter_by(
        user_id=current_user.id, subject_id=subject_id
    ).all()
    pages = []
    for doc in docs:
        for p in doc.pages:
            pages.append(
                {
                    "document_id": doc.id,
                    "document_title": doc.title,
                    "category": doc.category,
                    "page_number": p.page_number,
                    "text_content": p.text_content,
                }
            )
    return pages


@viva_bp.route("/sessions", methods=["GET"])
@login_required
def list_viva_sessions():
    """List past and active viva sessions for the authenticated user."""
    sessions = (
        VivaSession.query.filter_by(user_id=current_user.id)
        .order_by(VivaSession.created_at.desc(), VivaSession.id.desc())
        .all()
    )
    return jsonify({"sessions": [s.to_dict() for s in sessions]}), 200


@viva_bp.route("/sessions", methods=["POST"])
@login_required
def start_viva_session():
    """Start a new one-question-at-a-time viva session."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "viva_sessions")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    difficulty = str(payload.get("difficulty") or "medium").strip().lower()

    if not isinstance(subject_id, int) or not topic_name:
        return jsonify({"error": "subject_id and topic_name are required."}), 400
    if difficulty not in ("easy", "medium", "hard"):
        return jsonify({"error": "difficulty must be easy, medium, or hard."}), 400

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

    pages = _subject_pages(subject.id)
    q_data = generate_viva_question(
        topic_name=topic_name,
        difficulty=difficulty,
        turn_number=1,
        document_pages=pages,
    )

    if q_data.get("error"):
        return jsonify({"error": q_data["error"], "code": "insufficient_evidence"}), 422

    try:
        session = VivaSession(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            difficulty=difficulty,
            status="in_progress",
        )
        db.session.add(session)
        db.session.flush()

        db.session.add(
            VivaTurn(
                session_id=session.id,
                turn_number=1,
                question_text=q_data["question_text"],
                reference_answer=q_data["reference_answer"],
                source_reference=q_data["source_reference"],
                is_prerequisite_check=False,
            )
        )
        db.session.commit()
        return jsonify({"session": session.to_dict()}), 201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while starting viva."}), 500


@viva_bp.route("/sessions/<int:session_id>/answer", methods=["POST"])
@login_required
def submit_viva_answer(session_id: int):
    """Evaluate the student's answer and adaptively generate a follow-up question."""
    session = VivaSession.query.filter_by(
        id=session_id, user_id=current_user.id
    ).first()
    if session is None:
        return jsonify({"error": "Viva session not found."}), 404
    if session.status == "completed":
        return jsonify({"error": "Viva session is already completed."}), 400

    payload = request.get_json(silent=True) or {}
    answer = str(payload.get("answer") or "").strip()
    if not answer:
        return jsonify({"error": "Answer cannot be empty."}), 400

    current_turn = next(
        (t for t in reversed(session.turns) if t.student_answer is None), None
    )
    if current_turn is None:
        return jsonify({"error": "No pending viva question to answer."}), 400

    if not current_turn.source_reference:
        return jsonify({"error": "Insufficient relevant evidence to evaluate this question.",
                        "code": "insufficient_evidence"}), 422

    use_external_ai = bool(payload.get("use_external_ai", False))
    external_consent = bool(payload.get("external_consent", False))

    gemini_eval = None
    if use_external_ai:
        gemini_eval = evaluate_viva_with_gemini(
            user_id=current_user.id,
            user_saved_consent=bool(current_user.external_ai_consent),
            topic_name=session.topic_name,
            question_text=current_turn.question_text,
            student_answer=answer,
            reference_answer=current_turn.reference_answer or "",
            external_consent=external_consent,
        )

    if gemini_eval is not None:
        score = gemini_eval["overall_score"]
        eval_result = {
            "score": score,
            "clarity_label": "Strong" if score >= 8 else ("Developing" if score >= 5 else "Needs Work"),
            "feedback": gemini_eval["feedback"]
            + (f" Ideal answer: {gemini_eval['ideal_answer']}" if gemini_eval.get("ideal_answer") else ""),
        }
    else:
        eval_result = evaluate_academic_answer(
            student_answer=answer,
            reference_answer=current_turn.reference_answer,
            topic_name=session.topic_name,
            question_text=current_turn.question_text,
        )
    current_turn.student_answer = answer
    current_turn.score = eval_result["score"]
    current_turn.clarity_label = eval_result["clarity_label"]
    current_turn.feedback = eval_result["feedback"]

    # Adaptive follow-up (up to 3 turns; check prerequisite if score < 6)
    next_turn_num = len(session.turns) + 1
    if next_turn_num <= 3:
        follow_topic = session.topic_name
        is_prereq = False
        if eval_result["score"] < 6.0:
            prereq = TopicPrerequisite.query.filter_by(
                user_id=current_user.id,
                subject_id=session.subject_id,
                topic_name=session.topic_name,
            ).first()
            if prereq:
                follow_topic = prereq.prerequisite_topic
                is_prereq = True

        pages = _subject_pages(session.subject_id)
        prev_qs = [t.question_text for t in session.turns if t.question_text]
        q_data = generate_viva_question(
            topic_name=follow_topic,
            difficulty=session.difficulty,
            turn_number=next_turn_num,
            document_pages=pages,
            is_prerequisite_check=is_prereq,
            previous_questions=prev_qs,
            last_eval=eval_result,
        )
        if q_data.get("error") and is_prereq:
            is_prereq = False
            q_data = generate_viva_question(
                session.topic_name, session.difficulty, next_turn_num, pages, previous_questions=prev_qs, last_eval=eval_result
            )
        if not q_data.get("error"):
            db.session.add(
                VivaTurn(
                    session_id=session.id,
                    turn_number=next_turn_num,
                    question_text=q_data["question_text"],
                    reference_answer=q_data["reference_answer"],
                    source_reference=q_data["source_reference"],
                    is_prerequisite_check=is_prereq,
                )
            )
        else:
            next_turn_num = 4
    if next_turn_num > 3:
        scores = [t.score for t in session.turns if t.score is not None]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        session.overall_score = avg_score
        session.clarity_assessment = (
            "Strong"
            if avg_score >= 7.5
            else "Developing"
            if avg_score >= 5.0
            else "Needs Review"
        )
        strong_turns = [t.turn_number for t in session.turns if t.score is not None and t.score >= 7.5]
        weak_turns = [t.turn_number for t in session.turns if t.score is not None and t.score < 6.0]
        strength_note = f" Strengths on turn(s) {', '.join(map(str, strong_turns))}." if strong_turns else ""
        weak_note = f" Review '{session.topic_name}' fundamentals for turn(s) {', '.join(map(str, weak_turns))}." if weak_turns else ""
        session.final_summary = (
            f"Completed {len(scores)} viva turns on '{session.topic_name}' "
            f"with an estimated average score of {avg_score}/10 ({session.clarity_assessment})."
            f"{strength_note}{weak_note}"
        )
        if next_turn_num > 3 and len(scores) < 3:
            session.final_summary += " Further questions require more relevant study material."
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)

    try:
        db.session.commit()
        return jsonify({"session": session.to_dict()}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while evaluating answer."}), 500


@viva_bp.route("/sessions/<int:session_id>/complete", methods=["POST"])
@login_required
def finish_viva_early(session_id: int):
    """Complete a viva session and generate the final report."""
    session = VivaSession.query.filter_by(
        id=session_id, user_id=current_user.id
    ).first()
    if session is None:
        return jsonify({"error": "Viva session not found."}), 404

    scores = [t.score for t in session.turns if t.score is not None]
    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    session.overall_score = avg_score
    session.clarity_assessment = (
        "Strong"
        if avg_score is not None and avg_score >= 7.5
        else "Developing"
        if avg_score is not None and avg_score >= 5.0
        else "Needs Review" if avg_score is not None else "Insufficient evidence"
    )
    session.final_summary = (
        f"Viva finished after {len(scores)} answered turn(s) with estimated score {avg_score}/10."
        if scores else "Viva finished without enough evaluated answers to estimate a score."
    )
    session.status = "completed"
    session.completed_at = datetime.now(timezone.utc)

    try:
        db.session.commit()
        return jsonify({"session": session.to_dict()}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while completing viva."}), 500
