"""Database models for the Intelligent Study Planner."""

from datetime import datetime, timezone

from app.extensions import db


class StudyPlan(db.Model):
    """Represents a generated adaptive study plan."""

    __tablename__ = "study_plans"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    exam_date = db.Column(db.Date, nullable=False)
    daily_hours = db.Column(db.Float, nullable=False)
    target_marks = db.Column(db.Integer, nullable=True)
    subject_ids = db.Column(db.JSON, nullable=False, default=list)
    survival_mode = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    tasks = db.relationship(
        "StudyPlanTask",
        back_populates="plan",
        lazy="select",
        order_by="StudyPlanTask.scheduled_date, StudyPlanTask.schedule_order, StudyPlanTask.id",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_tasks: bool = True) -> dict[str, object]:
        """Serialize study plan metadata, progress, and optional tasks."""
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t.status == "completed")
        progress_percent = round((completed / total) * 100, 1) if total > 0 else 0.0

        data: dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "exam_date": self.exam_date.isoformat(),
            "daily_hours": self.daily_hours,
            "target_marks": self.target_marks,
            "subject_ids": self.subject_ids,
            "survival_mode": self.survival_mode,
            "total_tasks": total,
            "completed_tasks": completed,
            "progress_percent": progress_percent,
            "unscheduled_topics": [t.to_dict() for t in self.tasks if t.status == "unscheduled"],
            "required_additional_hours": round(sum(t.duration_hours for t in self.tasks
                                                  if t.status == "unscheduled"), 2),
            "created_at": self.created_at.isoformat(),
        }
        if include_tasks:
            ordered_tasks = sorted(self.tasks, key=lambda t: (
                t.scheduled_date is None, t.scheduled_date,
                t.schedule_order if t.schedule_order is not None else t.id, t.id,
            ))
            data["tasks"] = [t.to_dict() for t in ordered_tasks]
        return data


class StudyPlanTask(db.Model):
    """Represents a single scheduled study task inside a StudyPlan."""

    __tablename__ = "study_plan_tasks"

    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(
        db.Integer,
        db.ForeignKey("study_plans.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
    )
    topic_name = db.Column(db.String(255), nullable=False)
    scheduled_date = db.Column(db.Date, nullable=True, index=True)
    schedule_order = db.Column(db.Integer, nullable=True)
    duration_hours = db.Column(db.Float, nullable=False, default=1.0)
    priority_score = db.Column(db.Float, nullable=False, default=1.0)
    priority_reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    plan = db.relationship("StudyPlan", back_populates="tasks")
    subject = db.relationship("Subject")

    def to_dict(self) -> dict[str, object]:
        """Serialize task details."""
        return {
            "id": self.id,
            "plan_id": self.plan_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "topic_name": self.topic_name,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "duration_hours": self.duration_hours,
            "priority_score": self.priority_score,
            "priority_reason": self.priority_reason,
            "status": self.status,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
