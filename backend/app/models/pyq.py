"""Database models for Previous Year Question Paper (PYQ) Analysis."""

from datetime import datetime, timezone

from app.extensions import db


class PyqAnalysis(db.Model):
    """Stores a multi-paper PYQ analysis for a subject."""

    __tablename__ = "pyq_analyses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_ids = db.Column(db.JSON, nullable=False, default=list)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    repeated_groups_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    subject = db.relationship("Subject")
    questions = db.relationship(
        "PyqQuestion",
        back_populates="analysis",
        lazy="select",
        order_by="PyqQuestion.id",
        cascade="all, delete-orphan",
    )

    def to_analytics_dict(self) -> dict[str, object]:
        """Compute topic frequency, unit marks distribution, and priorities from stored questions."""
        topic_stats: dict[str, dict[str, object]] = {}
        unit_marks: dict[str, dict[str, object]] = {}
        repeat_groups: dict[int, list[dict[str, object]]] = {}

        for q in self.questions:
            topic_key = q.topic_name or "Unclassified"
            t_bucket = topic_stats.setdefault(
                topic_key,
                {
                    "topic_name": topic_key,
                    "unit_name": q.unit_name or "General",
                    "frequency": 0,
                    "known_marks": 0.0,
                    "unknown_marks_count": 0,
                    "years": set(),
                },
            )
            t_bucket["frequency"] += 1
            if q.marks is not None:
                t_bucket["known_marks"] += q.marks
            else:
                t_bucket["unknown_marks_count"] += 1
            if q.exam_year is not None:
                t_bucket["years"].add(q.exam_year)

            u_key = q.unit_name or "General"
            u_bucket = unit_marks.setdefault(
                u_key,
                {
                    "unit_name": u_key,
                    "question_count": 0,
                    "known_marks": 0.0,
                    "unknown_marks_count": 0,
                },
            )
            u_bucket["question_count"] += 1
            if q.marks is not None:
                u_bucket["known_marks"] += q.marks
            else:
                u_bucket["unknown_marks_count"] += 1

            if q.repeat_group_id is not None:
                repeat_groups.setdefault(q.repeat_group_id, []).append(q.to_dict())

        topic_frequency = sorted(
            [
                {
                    "topic_name": v["topic_name"],
                    "unit_name": v["unit_name"],
                    "frequency": v["frequency"],
                    "known_marks": round(v["known_marks"], 1),
                    "unknown_marks_count": v["unknown_marks_count"],
                    "years": sorted(v["years"]),
                }
                for v in topic_stats.values()
            ],
            key=lambda x: (x["frequency"], x["known_marks"]),
            reverse=True,
        )

        unit_distribution = sorted(
            [
                {
                    "unit_name": v["unit_name"],
                    "question_count": v["question_count"],
                    "known_marks": round(v["known_marks"], 1),
                    "unknown_marks_count": v["unknown_marks_count"],
                }
                for v in unit_marks.values()
            ],
            key=lambda x: (x["known_marks"], x["question_count"]),
            reverse=True,
        )

        repeated_clusters = [
            {
                "repeat_group_id": gid,
                "occurrence_count": len(items),
                "representative_question": items[0]["question_text"],
                "topic_name": items[0]["topic_name"],
                "questions": items,
            }
            for gid, items in repeat_groups.items()
            if len(items) > 1
        ]
        repeated_clusters.sort(key=lambda x: x["occurrence_count"], reverse=True)

        priorities = [
            {
                "topic_name": item["topic_name"],
                "unit_name": item["unit_name"],
                "priority_level": (
                    "High"
                    if item["frequency"] >= 3
                    else "Medium"
                    if item["frequency"] == 2
                    else "Standard"
                ),
                "reason": (
                    f"Appeared {item['frequency']} time(s) in analyzed papers"
                    + (
                        f" ({item['known_marks']} known marks)"
                        if item["known_marks"] > 0
                        else " (marks not specified)"
                    )
                ),
            }
            for item in topic_frequency[:8]
        ]

        return {
            "topic_frequency": topic_frequency,
            "unit_distribution": unit_distribution,
            "repeated_clusters": repeated_clusters,
            "priorities": priorities,
            "disclaimer": "Based on historical question frequency in uploaded papers; does not guarantee future exam questions.",
        }

    def to_dict(self, include_questions: bool = True) -> dict[str, object]:
        """Serialize analysis metadata, analytics, and questions."""
        data: dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "document_ids": self.document_ids,
            "total_questions": self.total_questions,
            "repeated_groups_count": self.repeated_groups_count,
            "analytics": self.to_analytics_dict(),
            "created_at": self.created_at.isoformat(),
        }
        if include_questions:
            data["questions"] = [q.to_dict() for q in self.questions]
        return data


class PyqQuestion(db.Model):
    """Represents a single extracted question from a PYQ PDF."""

    __tablename__ = "pyq_questions"

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer,
        db.ForeignKey("pyq_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("study_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_title = db.Column(db.String(200), nullable=False)
    page_number = db.Column(db.Integer, nullable=False, default=1)
    exam_year = db.Column(db.Integer, nullable=True)
    marks = db.Column(db.Float, nullable=True)
    question_text = db.Column(db.Text, nullable=False)
    unit_name = db.Column(db.String(200), nullable=True)
    topic_name = db.Column(db.String(255), nullable=True)
    repeat_group_id = db.Column(db.Integer, nullable=True)

    analysis = db.relationship("PyqAnalysis", back_populates="questions")

    def to_dict(self) -> dict[str, object]:
        """Serialize extracted question and evidence metadata."""
        return {
            "id": self.id,
            "analysis_id": self.analysis_id,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "page_number": self.page_number,
            "exam_year": self.exam_year,
            "marks": self.marks,
            "question_text": self.question_text,
            "unit_name": self.unit_name,
            "topic_name": self.topic_name,
            "repeat_group_id": self.repeat_group_id,
        }
