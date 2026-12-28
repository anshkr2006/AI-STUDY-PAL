"""Protected REST APIs for Intelligent Quiz System."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.document import StudyDocument
from app.models.quiz import (
    DIFFICULTY_LEVELS,
    QuizAttempt,
    QuizQuestionBank,
    QuizResponse,
)
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.quiz_generator import (
    generate_grounded_mcqs,
    generate_mcqs_with_gemini,
    validate_mcq_payload,
)
from app.services.topic_matcher import resolve_topic_name

quizzes_bp = Blueprint("quizzes", __name__)


@quizzes_bp.route("/questions", methods=["GET"])
@login_required
def list_question_bank():
    """List manual & generated questions owned by the authenticated user."""
    query = QuizQuestionBank.query.filter_by(user_id=current_user.id)
    subject_id = request.args.get("subject_id", "").strip()
    if subject_id:
        try:
            query = query.filter_by(subject_id=int(subject_id))
        except ValueError:
            return jsonify({"error": "Invalid subject_id."}), 400
    questions = query.order_by(QuizQuestionBank.id.desc()).all()
    return jsonify({"questions": [q.to_review_dict() for q in questions]}), 200


@quizzes_bp.route("/questions", methods=["POST"])
@login_required
def create_manual_question():
    """Add a manual MCQ to the user's question bank."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    difficulty = str(payload.get("difficulty") or "medium").strip().lower()
    explanation = str(payload.get("explanation") or "").strip()

    if not isinstance(subject_id, int):
        return jsonify({"error": "subject_id is required."}), 400

    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    errors = validate_mcq_payload(payload)
    if not topic_name:
        errors["topic_name"] = "Topic name is required."
    if difficulty not in DIFFICULTY_LEVELS:
        errors["difficulty"] = "Difficulty must be easy, medium, or hard."
    if not explanation:
        errors["explanation"] = "Explanation is required."

    if errors:
        return jsonify({"error": "Invalid input.", "details": errors}), 400

    try:
        q = QuizQuestionBank(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            difficulty=difficulty,
            question_text=payload["question_text"].strip(),
            options=[o.strip() for o in payload["options"]],
            correct_index=payload["correct_index"],
            explanation=explanation,
            is_ai_generated=False,
        )
        db.session.add(q)
        db.session.commit()
        return jsonify({"message": "Question added.", "question": q.to_review_dict()}), 201
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving question."}), 500


@quizzes_bp.route("/start", methods=["POST"])
@login_required
def start_quiz():
    """Start a topic-specific quiz (using question bank and/or source-grounded generation)."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "quiz_attempts")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    topic_name = str(payload.get("topic_name") or "").strip()
    difficulty = str(payload.get("difficulty") or "medium").strip().lower()
    count = payload.get("count", 5)
    time_limit_seconds = payload.get("time_limit_seconds", 300)

    if not isinstance(subject_id, int) or not topic_name:
        return jsonify({"error": "subject_id and topic_name are required."}), 400
    if difficulty not in DIFFICULTY_LEVELS:
        return jsonify({"error": "difficulty must be easy, medium, or hard."}), 400
    if not isinstance(count, int) or not (1 <= count <= 20):
        return jsonify({"error": "count must be between 1 and 20."}), 400
    if not isinstance(time_limit_seconds, int) or time_limit_seconds < 30:
        return jsonify({"error": "time_limit_seconds must be at least 30."}), 400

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

    # 1. Gather matching bank questions first
    bank_questions = (
        QuizQuestionBank.query.filter_by(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            difficulty=difficulty,
        )
        .order_by(QuizQuestionBank.id.desc())
        .limit(count)
        .all()
    )

    selected_questions = list(bank_questions)

    # 2. Generate source-grounded MCQs if more questions are needed
    if len(selected_questions) < count:
        needed = count - len(selected_questions)
        docs = StudyDocument.query.filter_by(
            user_id=current_user.id, subject_id=subject.id
        ).all()
        doc_pages = []
        for doc in docs:
            for page in doc.pages:
                doc_pages.append(
                    {
                        "document_id": doc.id,
                        "document_title": doc.title,
                        "category": doc.category,
                        "page_number": page.page_number,
                        "text_content": page.text_content,
                    }
                )
        use_external_ai = bool(payload.get("use_external_ai", False))
        external_consent = bool(payload.get("external_consent", False))
        generated_dicts = []
        if use_external_ai and doc_pages:
            joined_notes = "\n\n".join(str(p.get("text_content") or "")[:900] for p in doc_pages[:5])
            generated_dicts = generate_mcqs_with_gemini(
                user_id=current_user.id,
                user_saved_consent=bool(current_user.external_ai_consent),
                topic_name=topic_name,
                evidence_text=joined_notes,
                difficulty=difficulty,
                count=needed,
                external_consent=external_consent,
            )
        if not generated_dicts:
            generated_dicts = generate_grounded_mcqs(
                topic_name=topic_name,
                difficulty=difficulty,
                count=needed,
            document_pages=doc_pages,
        )
        for g in generated_dicts:
            q_row = QuizQuestionBank(
                user_id=current_user.id,
                subject_id=subject.id,
                topic_name=g["topic_name"],
                difficulty=g["difficulty"],
                question_text=g["question_text"],
                options=g["options"],
                correct_index=g["correct_index"],
                explanation=g["explanation"],
                source_reference=g["source_reference"],
                is_ai_generated=True,
            )
            db.session.add(q_row)
            db.session.flush()
            selected_questions.append(q_row)

    if not selected_questions:
        return (
            jsonify(
                {
                    "error": "No questions available. Upload study materials for this subject or add questions to the bank."
                }
            ),
            400,
        )

    try:
        attempt = QuizAttempt(
            user_id=current_user.id,
            subject_id=subject.id,
            topic_name=topic_name,
            difficulty=difficulty,
            time_limit_seconds=time_limit_seconds,
            total_questions=len(selected_questions),
            status="in_progress",
        )
        db.session.add(attempt)
        db.session.flush()

        for q in selected_questions:
            db.session.add(QuizResponse(attempt_id=attempt.id, question_id=q.id))

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Quiz started.",
                    "attempt": attempt.to_dict(include_answers=False),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while starting quiz."}), 500


@quizzes_bp.route("/attempts/<int:attempt_id>/submit", methods=["POST"])
@login_required
def submit_quiz(attempt_id: int):
    """Submit answers for an active quiz attempt and return graded results."""
    attempt = QuizAttempt.query.filter_by(
        id=attempt_id, user_id=current_user.id
    ).first()
    if attempt is None:
        return jsonify({"error": "Quiz attempt not found."}), 404
    if attempt.status == "submitted":
        return jsonify({"error": "Quiz attempt has already been submitted."}), 400

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    answers = payload.get("answers", {})
    if not isinstance(answers, dict):
        return jsonify({"error": "answers must be an object mapping question_id to option index."}), 400

    duration_seconds = payload.get("duration_seconds")
    if duration_seconds is not None:
        try:
            duration_seconds = max(0, int(duration_seconds))
        except (TypeError, ValueError):
            return jsonify({"error": "duration_seconds must be an integer."}), 400

    correct_count = 0
    for resp in attempt.responses:
        raw_sel = answers.get(str(resp.question_id))
        if raw_sel is None:
            raw_sel = answers.get(resp.question_id)
        if isinstance(raw_sel, int) and 0 <= raw_sel <= 3:
            resp.selected_index = raw_sel
            resp.is_correct = raw_sel == resp.question.correct_index
            if resp.is_correct:
                correct_count += 1
        else:
            resp.selected_index = None
            resp.is_correct = False

    attempt.correct_count = correct_count
    attempt.score_percent = (
        round((correct_count / attempt.total_questions) * 100, 1)
        if attempt.total_questions > 0
        else 0.0
    )
    attempt.duration_seconds = duration_seconds
    attempt.status = "submitted"
    attempt.submitted_at = datetime.now(timezone.utc)

    try:
        from app.services.mistake_service import record_quiz_attempt_mistakes

        mistake_summary = record_quiz_attempt_mistakes(attempt)
        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Quiz submitted.",
                    "attempt": attempt.to_dict(include_answers=True),
                    "mistake_summary": mistake_summary,
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while submitting quiz."}), 500


@quizzes_bp.route("/attempts", methods=["GET"])
@login_required
def list_attempts():
    """List quiz attempts and topic-wise accuracy for the authenticated user."""
    query = QuizAttempt.query.filter_by(user_id=current_user.id)
    subject_id = request.args.get("subject_id", "").strip()
    if subject_id:
        try:
            query = query.filter_by(subject_id=int(subject_id))
        except ValueError:
            return jsonify({"error": "Invalid subject_id."}), 400

    attempts = query.order_by(
        QuizAttempt.created_at.desc(), QuizAttempt.id.desc()
    ).all()

    topic_map: dict[tuple[int, str], dict[str, int]] = {}
    subject_names = {a.subject_id: a.subject.name if a.subject else None for a in attempts}
    for a in attempts:
        if a.status != "submitted":
            continue
        b = topic_map.setdefault((a.subject_id, a.topic_name), {"correct": 0, "total": 0, "attempts": 0})
        b["correct"] += a.correct_count
        b["total"] += a.total_questions
        b["attempts"] += 1

    topic_accuracy = [
        {
            "topic_name": topic_name,
            "subject_id": subject_id,
            "subject_name": subject_names[subject_id],
            "accuracy_percent": round((v["correct"] / v["total"]) * 100, 1)
            if v["total"] > 0
            else 0.0,
            "attempts": v["attempts"],
            "total_questions": v["total"],
        }
        for (subject_id, topic_name), v in topic_map.items()
    ]

    return (
        jsonify(
            {
                "attempts": [
                    a.to_dict(include_answers=(a.status == "submitted"))
                    for a in attempts
                ],
                "topic_accuracy": topic_accuracy,
            }
        ),
        200,
    )


@quizzes_bp.route("/attempts/<int:attempt_id>", methods=["GET"])
@login_required
def get_attempt(attempt_id: int):
    """Fetch a single quiz attempt (hiding solutions if still in_progress)."""
    attempt = QuizAttempt.query.filter_by(
        id=attempt_id, user_id=current_user.id
    ).first()
    if attempt is None:
        return jsonify({"error": "Quiz attempt not found."}), 404
    return (
        jsonify(
            {
                "attempt": attempt.to_dict(
                    include_answers=(attempt.status == "submitted")
                )
            }
        ),
        200,
    )
