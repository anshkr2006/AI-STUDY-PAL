"""Protected REST API for the Performance Analytics Dashboard."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify
from flask_login import current_user, login_required

from app.models.document import StudyDocument
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.quiz import QuizAttempt
from app.models.revision import RevisionCard, RevisionLog
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.viva import VivaSession
from app.services.topic_matcher import resolve_topic_name
from app.services.weakness_engine import (
    MIN_QUESTIONS_FOR_STRONG,
    classify_mastery_status,
)

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/overview", methods=["GET"])
@login_required
def get_analytics_overview():
    """Aggregate real academic metrics from PostgreSQL for the authenticated user."""
    today = datetime.now(timezone.utc).date()
    subjects = (
        Subject.query.filter_by(user_id=current_user.id)
        .order_by(Subject.created_at.desc(), Subject.id.desc())
        .all()
    )
    documents = StudyDocument.query.filter_by(user_id=current_user.id).all()
    analyses = (
        SyllabusAnalysis.query.filter_by(user_id=current_user.id)
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .all()
    )
    attempts = (
        QuizAttempt.query.filter_by(user_id=current_user.id, status="submitted")
        .order_by(QuizAttempt.submitted_at.asc(), QuizAttempt.id.asc())
        .all()
    )
    plans = (
        StudyPlan.query.filter_by(user_id=current_user.id)
        .order_by(StudyPlan.exam_date.asc())
        .all()
    )
    cards = RevisionCard.query.filter_by(user_id=current_user.id).all()
    total_reviews = RevisionLog.query.filter_by(user_id=current_user.id).count()
    vivas = (
        VivaSession.query.filter_by(user_id=current_user.id)
        .order_by(VivaSession.created_at.desc())
        .all()
    )

    # Latest syllabus coverage and canonical topics per subject
    latest_cov_by_subj: dict[int, float] = {}
    latest_analysis_by_subj: dict[int, int] = {}
    for a in analyses:
        if a.subject_id not in latest_cov_by_subj:
            latest_cov_by_subj[a.subject_id] = a.overall_coverage
            latest_analysis_by_subj[a.subject_id] = a.id

    canon_topics_by_subj: dict[int, list[dict[str, object]]] = {}
    if latest_analysis_by_subj:
        analysis_ids = list(latest_analysis_by_subj.values())
        subj_by_analysis = {aid: sid for sid, aid in latest_analysis_by_subj.items()}
        for st in SyllabusTopic.query.filter(SyllabusTopic.analysis_id.in_(analysis_ids)).all():
            sid = subj_by_analysis.get(st.analysis_id)
            if sid is not None:
                canon_topics_by_subj.setdefault(sid, []).append(
                    {"id": st.id, "topic_name": st.topic_name}
                )

    # Quiz stats per subject and per canonical topic (quiz-only scope preserved)
    quiz_by_subj: dict[int, dict[str, int]] = {}
    topic_stats: dict[tuple[int, str], dict[str, int]] = {}
    subject_names = {s.id: s.name for s in subjects}
    quiz_trends = []
    for att in attempts:
        sb = quiz_by_subj.setdefault(att.subject_id, {"correct": 0, "total": 0})
        sb["correct"] += att.correct_count
        sb["total"] += att.total_questions

        resolved_topic = att.topic_name
        canon_list = canon_topics_by_subj.get(att.subject_id)
        if canon_list:
            match = resolve_topic_name(att.topic_name, canon_list)
            if match["status"] in ("exact", "matched") and match["canonical_name"]:
                resolved_topic = str(match["canonical_name"])

        tb = topic_stats.setdefault((att.subject_id, resolved_topic), {"correct": 0, "total": 0})
        tb["correct"] += att.correct_count
        tb["total"] += att.total_questions

        quiz_trends.append(
            {
                "id": att.id,
                "topic_name": att.topic_name,
                "subject_id": att.subject_id,
                "subject_name": subject_names.get(att.subject_id),
                "score_percent": att.score_percent,
                "submitted_at": (
                    att.submitted_at.isoformat()
                    if att.submitted_at
                    else att.created_at.isoformat()
                ),
            }
        )

    weak_concepts = []
    developing_concepts = []
    strong_concepts = []
    for (subject_id, t_name), b in topic_stats.items():
        if b["total"] <= 0:
            continue
        acc = round((b["correct"] / b["total"]) * 100, 1)
        status = classify_mastery_status(acc, b["total"])
        entry = {
            "topic_name": t_name,
            "subject_id": subject_id,
            "subject_name": subject_names.get(subject_id),
            "accuracy_percent": acc,
            "total_questions": b["total"],
            "mastery_status": status,
        }
        if status == "weak":
            weak_concepts.append(entry)
        elif status == "developing":
            developing_concepts.append(entry)
        elif status == "strong":
            strong_concepts.append(entry)

    # Subject-wise progress
    subject_progress = []
    for subj in subjects:
        doc_count = sum(1 for d in documents if d.subject_id == subj.id)
        cov = latest_cov_by_subj.get(subj.id)
        q_stat = quiz_by_subj.get(subj.id)
        quiz_acc = (
            round((q_stat["correct"] / q_stat["total"]) * 100, 1)
            if q_stat and q_stat["total"] > 0
            else None
        )
        subject_progress.append(
            {
                "id": subj.id,
                "name": subj.name,
                "subject_code": subj.subject_code,
                "semester": subj.semester,
                "document_count": doc_count,
                "syllabus_coverage": cov,
                "quiz_accuracy": quiz_acc,
            }
        )

    # Study plan completion & upcoming exams
    total_plan_tasks = sum(len(p.tasks) for p in plans)
    completed_plan_tasks = sum(
        sum(1 for t in p.tasks if t.status == "completed") for p in plans
    )
    plan_completion_percent = (
        round((completed_plan_tasks / total_plan_tasks) * 100, 1)
        if total_plan_tasks > 0
        else None
    )

    upcoming_exams = [
        {
            "plan_id": p.id,
            "title": p.title,
            "exam_date": p.exam_date.isoformat(),
            "days_remaining": (p.exam_date - today).days,
            "survival_mode": p.survival_mode,
        }
        for p in plans
        if p.exam_date >= today
    ]

    # Revision progress
    due_today_count = sum(1 for c in cards if c.next_review_date <= today)
    revision_summary = {
        "total_cards": len(cards),
        "due_today": due_today_count,
        "total_reviews": total_reviews,
    }

    # Mistake Notebook summary (Phase 8B)
    from app.services.mistake_service import get_mistake_summary

    mistake_summary = get_mistake_summary(current_user.id)

    # Recommended next study task (from real stored state)
    next_task = None
    if due_today_count > 0:
        next_task = {
            "type": "revision",
            "title": f"Complete {due_today_count} due flashcard(s) in Smart Revision",
            "route": "/dashboard/revision",
        }
    else:
        pending_task = (
            StudyPlanTask.query.join(StudyPlan)
            .filter(
                StudyPlan.user_id == current_user.id,
                StudyPlanTask.status == "pending",
                StudyPlanTask.scheduled_date.is_not(None),
            )
            .order_by(StudyPlanTask.scheduled_date.asc(), StudyPlanTask.priority_score.desc())
            .first()
        )
        if pending_task:
            next_task = {
                "type": "planner",
                "title": f"Study '{pending_task.topic_name}' (scheduled {pending_task.scheduled_date.isoformat()})",
                "route": "/dashboard/planner",
            }
        elif weak_concepts:
            next_task = {
                "type": "quiz",
                "title": f"Practice weak concept '{weak_concepts[0]['topic_name']}' in {weak_concepts[0]['subject_name']} ({weak_concepts[0]['accuracy_percent']}%)",
                "route": "/dashboard/quizzes",
            }
        elif int(mistake_summary.get("repeated_count") or 0) > 0:
            next_task = {
                "type": "mistakes",
                "title": f"Review {mistake_summary['repeated_count']} repeated mistake(s) in Mistake Notebook",
                "route": "/dashboard/mistakes",
            }
        elif not subjects:
            next_task = {
                "type": "subjects",
                "title": "Add your first course in My Subjects",
                "route": "/dashboard/subjects",
            }
        elif not documents:
            next_task = {
                "type": "materials",
                "title": "Upload a syllabus or notes PDF in Study Materials",
                "route": "/dashboard/materials",
            }

    # Recent activity feed (from real DB records)
    activity: list[dict[str, object]] = []
    for s in subjects[:3]:
        activity.append(
            {
                "kind": "subject",
                "label": f"Added subject {s.name}",
                "timestamp": s.created_at.isoformat(),
                "route": f"/dashboard/subjects/{s.id}",
            }
        )
    for d in documents[:3]:
        activity.append(
            {
                "kind": "document",
                "label": f"Uploaded {d.category.upper()} PDF: {d.title}",
                "timestamp": d.created_at.isoformat(),
                "route": "/dashboard/materials",
            }
        )
    for att in attempts[-3:]:
        activity.append(
            {
                "kind": "quiz",
                "label": f"Completed {att.topic_name} quiz ({att.score_percent}%)",
                "timestamp": (
                    att.submitted_at.isoformat()
                    if att.submitted_at
                    else att.created_at.isoformat()
                ),
                "route": "/dashboard/quizzes",
            }
        )
    for v in vivas[:2]:
        activity.append(
            {
                "kind": "viva",
                "label": f"Viva session on {v.topic_name} ({v.status})",
                "timestamp": v.created_at.isoformat(),
                "route": "/dashboard/viva",
            }
        )
    activity.sort(key=lambda x: x["timestamp"], reverse=True)

    avg_syllabus_cov = (
        round(sum(latest_cov_by_subj.values()) / len(latest_cov_by_subj), 1)
        if latest_cov_by_subj
        else None
    )

    from app.services.adaptive_learning import get_adaptive_dashboard_summary
    adaptive_summary = get_adaptive_dashboard_summary(current_user.id)
    from app.services.exam_priority_engine import get_exam_priority_dashboard_summary
    exam_priority_summary = get_exam_priority_dashboard_summary(current_user.id)
    from app.models.mock_exam import MockExamAttempt
    completed_mocks = (
        MockExamAttempt.query.filter(
            MockExamAttempt.user_id == current_user.id,
            MockExamAttempt.status.in_(("submitted", "expired")),
        )
        .order_by(MockExamAttempt.submitted_at.desc())
        .all()
    )
    active_mock_exists = (
        MockExamAttempt.query.filter_by(user_id=current_user.id, status="in_progress").first() is not None
    )
    latest_mock_pct = (
        completed_mocks[0].result_summary.get("marks_percent")
        if completed_mocks and isinstance(completed_mocks[0].result_summary, dict)
        else None
    )
    mock_exam_summary = {
        "completed_count": len(completed_mocks),
        "latest_marks_percent": latest_mock_pct,
        "has_active_attempt": active_mock_exists,
    }

    return (
        jsonify(
            {
                "totals": {
                    "subjects": len(subjects),
                    "documents": len(documents),
                    "quizzes_completed": len(attempts),
                    "vivas_total": len(vivas),
                },
                "syllabus_coverage_avg": avg_syllabus_cov,
                "subject_progress": subject_progress,
                "quiz_trends": quiz_trends[-10:],
                "weak_concepts": weak_concepts,
                "developing_concepts": developing_concepts,
                "strong_concepts": strong_concepts,
                "mastery_rule": {
                    "min_questions_for_strong": MIN_QUESTIONS_FOR_STRONG,
                    "weak_below_percent": 60,
                    "strong_at_least_percent": 80,
                },
                "plan_completion": {
                    "completed_tasks": completed_plan_tasks,
                    "total_tasks": total_plan_tasks,
                    "percent": plan_completion_percent,
                },
                "revision_summary": revision_summary,
                "mistake_summary": mistake_summary,
                "adaptive_summary": adaptive_summary,
                "exam_priority_summary": exam_priority_summary,
                "mock_exam_summary": mock_exam_summary,
                "upcoming_exams": upcoming_exams,
                "recommended_next_task": next_task,
                "recent_activity": activity[:8],
            }
        ),
        200,
    )
