"""Protected REST APIs for the Intelligent Study Planner."""

from datetime import date, datetime, timedelta, timezone
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.prerequisite import TopicPrerequisite
from app.models.pyq import PyqAnalysis
from app.models.quiz import QuizAttempt
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis
from app.services.planner_engine import allocate_tasks, generate_study_schedule

planner_bp = Blueprint("planner", __name__)


@planner_bp.route("/plans", methods=["GET"])
@login_required
def list_plans():
    """List study plans owned by the authenticated user."""
    plans = (
        StudyPlan.query.filter_by(user_id=current_user.id)
        .order_by(StudyPlan.created_at.desc(), StudyPlan.id.desc())
        .all()
    )
    return jsonify({"plans": [p.to_dict(include_tasks=True) for p in plans]}), 200


@planner_bp.route("/plans", methods=["POST"])
@login_required
def create_plan():
    """Generate and persist a new adaptive study plan."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "study_plans")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    raw_exam_date = str(payload.get("exam_date") or "").strip()
    try:
        exam_date = date.fromisoformat(raw_exam_date)
    except ValueError:
        return jsonify({"error": "exam_date must be a valid YYYY-MM-DD date."}), 400

    today = datetime.now(timezone.utc).date()
    if exam_date < today:
        return jsonify({"error": "exam_date cannot be in the past."}), 400

    try:
        daily_hours = float(payload.get("daily_hours", 2.0))
    except (TypeError, ValueError):
        return jsonify({"error": "daily_hours must be a number."}), 400
    if not (0.5 <= daily_hours <= 16.0):
        return jsonify({"error": "daily_hours must be between 0.5 and 16."}), 400

    subject_ids = payload.get("subject_ids")
    if not isinstance(subject_ids, list) or not subject_ids or not all(
        isinstance(i, int) for i in subject_ids
    ):
        return jsonify({"error": "Select at least one subject."}), 400

    subjects = Subject.query.filter(
        Subject.id.in_(subject_ids), Subject.user_id == current_user.id
    ).all()
    if len(subjects) != len(set(subject_ids)):
        return jsonify({"error": "One or more selected subjects were not found."}), 404

    target_marks = payload.get("target_marks")
    if target_marks is not None and target_marks != "":
        try:
            target_marks = int(target_marks)
        except (TypeError, ValueError):
            return jsonify({"error": "target_marks must be an integer."}), 400
    else:
        target_marks = None

    completed_raw = payload.get("completed_topics") or []
    completed_topics = {
        str(t).strip().lower() for t in completed_raw if isinstance(t, str) and t.strip()
    }
    survival_mode = bool(payload.get("survival_mode", False))
    title = str(payload.get("title") or "").strip() or f"Exam Plan ({exam_date.isoformat()})"

    # Gather real syllabus topics, quiz weaknesses, PYQ frequencies, and prerequisites
    topics_metadata: list[dict[str, object]] = []
    prereq_edges: list[dict[str, object]] = []

    for subj in subjects:
        seen_topics: dict[str, dict[str, object]] = {}

        latest_syl = (
            SyllabusAnalysis.query.filter_by(
                user_id=current_user.id, subject_id=subj.id
            )
            .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
            .first()
        )
        if latest_syl:
            for t in latest_syl.topics:
                seen_topics[t.topic_name] = {
                    "subject_id": subj.id,
                    "topic_name": t.topic_name,
                    "gap_status": t.status,
                    "weakness_status": "untested",
                    "pyq_frequency": 0,
                }

        # Quiz weakness data
        attempts = QuizAttempt.query.filter_by(
            user_id=current_user.id, subject_id=subj.id, status="submitted"
        ).all()
        quiz_agg: dict[str, dict[str, int]] = {}
        for a in attempts:
            b = quiz_agg.setdefault(a.topic_name, {"correct": 0, "total": 0})
            b["correct"] += a.correct_count
            b["total"] += a.total_questions

        for t_name, b in quiz_agg.items():
            acc = (b["correct"] / b["total"]) * 100 if b["total"] > 0 else 0.0
            w_status = "weak" if acc < 60 else "developing" if acc < 80 else "strong"
            entry = seen_topics.setdefault(
                t_name,
                {
                    "subject_id": subj.id,
                    "topic_name": t_name,
                    "gap_status": "untested",
                    "weakness_status": w_status,
                    "pyq_frequency": 0,
                },
            )
            entry["weakness_status"] = w_status

        # PYQ frequency
        latest_pyq = (
            PyqAnalysis.query.filter_by(user_id=current_user.id, subject_id=subj.id)
            .order_by(PyqAnalysis.created_at.desc(), PyqAnalysis.id.desc())
            .first()
        )
        if latest_pyq:
            for tf in latest_pyq.to_analytics_dict().get("topic_frequency", []):
                t_name = tf["topic_name"]
                if t_name != "Unclassified":
                    entry = seen_topics.setdefault(
                        t_name,
                        {
                            "subject_id": subj.id,
                            "topic_name": t_name,
                            "gap_status": "untested",
                            "weakness_status": "untested",
                            "pyq_frequency": 0,
                        },
                    )
                    entry["pyq_frequency"] = tf["frequency"]

        edges = TopicPrerequisite.query.filter_by(
            user_id=current_user.id, subject_id=subj.id
        ).all()
        for e in edges:
            prereq_edges.append(e.to_dict())
            for t_name in (e.prerequisite_topic, e.topic_name):
                seen_topics.setdefault(
                    t_name,
                    {
                        "subject_id": subj.id,
                        "topic_name": t_name,
                        "gap_status": "untested",
                        "weakness_status": "untested",
                        "pyq_frequency": 0,
                    },
                )

        # Fallback if subject has no syllabus/quiz/PYQ/prerequisite topics yet
        if not seen_topics:
            seen_topics[f"{subj.name} Core Review"] = {
                "subject_id": subj.id,
                "topic_name": f"{subj.name} Core Review",
                "gap_status": "missing",
                "weakness_status": "untested",
                "pyq_frequency": 0,
            }

        topics_metadata.extend(seen_topics.values())

    tasks_data, effective_survival = generate_study_schedule(
        start_date=today,
        exam_date=exam_date,
        daily_hours=daily_hours,
        topics_metadata=topics_metadata,
        prerequisite_edges=prereq_edges,
        completed_topics=completed_topics,
        survival_mode=survival_mode,
    )

    if not tasks_data:
        return jsonify({"error": "All topics are already marked completed."}), 400

    try:
        plan = StudyPlan(
            user_id=current_user.id,
            title=title,
            exam_date=exam_date,
            daily_hours=daily_hours,
            target_marks=target_marks,
            subject_ids=sorted(set(subject_ids)),
            survival_mode=effective_survival,
        )
        db.session.add(plan)
        db.session.flush()

        for order, t in enumerate(tasks_data):
            db.session.add(
                StudyPlanTask(
                    plan_id=plan.id,
                    subject_id=t["subject_id"],
                    topic_name=t["topic_name"],
                    scheduled_date=t["scheduled_date"],
                    duration_hours=t["duration_hours"],
                    priority_score=t["priority_score"],
                    priority_reason=t["priority_reason"],
                    status=t["status"],
                    schedule_order=order,
                )
            )

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Study plan generated.",
                    "plan": plan.to_dict(include_tasks=True),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while saving study plan."}), 500


@planner_bp.route("/tasks/<int:task_id>", methods=["PATCH"])
@login_required
def update_task_status(task_id: int):
    """Mark a study plan task as completed or pending."""
    task = (
        StudyPlanTask.query.join(StudyPlan)
        .filter(StudyPlanTask.id == task_id, StudyPlan.user_id == current_user.id)
        .first()
    )
    if task is None:
        return jsonify({"error": "Task not found."}), 404

    payload = request.get_json(silent=True) or {}
    status = str(payload.get("status") or "").strip().lower()
    if status not in ("pending", "completed"):
        return jsonify({"error": "status must be 'pending' or 'completed'."}), 400

    task.status = "unscheduled" if status == "pending" and task.scheduled_date is None else status
    task.completed_at = (
        datetime.now(timezone.utc) if status == "completed" else None
    )
    try:
        db.session.commit()
        return jsonify({"task": task.to_dict(), "plan": task.plan.to_dict()}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while updating task."}), 500


@planner_bp.route("/plans/<int:plan_id>/reschedule", methods=["POST"])
@login_required
def reschedule_missed_tasks(plan_id: int):
    """Reschedule pending/missed tasks starting from today while respecting daily_hours."""
    plan = StudyPlan.query.filter_by(id=plan_id, user_id=current_user.id).first()
    if plan is None:
        return jsonify({"error": "Study plan not found."}), 404

    today = datetime.now(timezone.utc).date()
    pending_tasks = [t for t in plan.tasks if t.status != "completed"]
    occupied = {}
    for task in plan.tasks:
        if task.status == "completed" and task.scheduled_date:
            occupied[task.scheduled_date] = occupied.get(task.scheduled_date, 0) + task.duration_hours
    edges = TopicPrerequisite.query.filter(
        TopicPrerequisite.user_id == current_user.id,
        TopicPrerequisite.subject_id.in_(plan.subject_ids),
    ).all()
    allocated = allocate_tasks(
        today, plan.exam_date, plan.daily_hours,
        [{"id": t.id, "subject_id": t.subject_id, "topic_name": t.topic_name,
          "duration_hours": t.duration_hours, "priority_score": t.priority_score}
         for t in pending_tasks],
        [e.to_dict() for e in edges], occupied,
    )
    by_id = {t.id: t for t in pending_tasks}
    for order, item in enumerate(allocated):
        task = by_id[item["id"]]
        task.schedule_order = order
        task.scheduled_date = item["scheduled_date"]
        task.status = item["status"]

    try:
        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Missed and pending tasks rescheduled.",
                    "plan": plan.to_dict(include_tasks=True),
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while rescheduling."}), 500


@planner_bp.route("/plans/<int:plan_id>", methods=["DELETE"])
@login_required
def delete_plan(plan_id: int):
    """Delete an owned study plan."""
    plan = StudyPlan.query.filter_by(id=plan_id, user_id=current_user.id).first()
    if plan is None:
        return jsonify({"error": "Study plan not found."}), 404
    try:
        db.session.delete(plan)
        db.session.commit()
        return jsonify({"message": "Study plan deleted."}), 200
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting plan."}), 500
