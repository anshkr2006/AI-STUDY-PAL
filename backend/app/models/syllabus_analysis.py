"""Database models for Syllabus vs Notes Gap Analysis."""

from datetime import datetime, timezone

from app.extensions import db


class SyllabusAnalysis(db.Model):
    """Stores a completed syllabus-vs-notes coverage analysis."""

    __tablename__ = "syllabus_analyses"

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
    syllabus_document_id = db.Column(
        db.Integer,
        db.ForeignKey("study_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    note_document_ids = db.Column(db.JSON, nullable=False, default=list)
    overall_coverage = db.Column(db.Float, nullable=False, default=0.0)
    covered_count = db.Column(db.Integer, nullable=False, default=0)
    partial_count = db.Column(db.Integer, nullable=False, default=0)
    missing_count = db.Column(db.Integer, nullable=False, default=0)
    total_topics = db.Column(db.Integer, nullable=False, default=0)
    method_used = db.Column(db.String(60), nullable=False, default="tfidf+keyword")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    subject = db.relationship("Subject")
    syllabus_document = db.relationship("StudyDocument")
    topics = db.relationship(
        "SyllabusTopic",
        back_populates="analysis",
        lazy="select",
        order_by="SyllabusTopic.unit_order, SyllabusTopic.id",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_topics: bool = True) -> dict[str, object]:
        """Serialize analysis summary and optional topic breakdown."""
        unit_map: dict[str, dict[str, object]] = {}
        for topic in self.topics:
            bucket = unit_map.setdefault(
                topic.unit_name,
                {
                    "unit_name": topic.unit_name,
                    "unit_order": topic.unit_order,
                    "scores": [],
                    "covered": 0,
                    "partial": 0,
                    "missing": 0,
                },
            )
            bucket["scores"].append(topic.coverage_score)
            bucket[topic.status] = bucket.get(topic.status, 0) + 1

        unit_summary = []
        for u in sorted(unit_map.values(), key=lambda x: x["unit_order"]):
            scores = u["scores"]
            avg = round((sum(scores) / len(scores)) * 100, 1) if scores else 0.0
            unit_summary.append(
                {
                    "unit_name": u["unit_name"],
                    "unit_order": u["unit_order"],
                    "coverage_percent": avg,
                    "covered": u["covered"],
                    "partial": u["partial"],
                    "missing": u["missing"],
                    "total": len(scores),
                }
            )

        data: dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "syllabus_document_id": self.syllabus_document_id,
            "syllabus_title": (
                self.syllabus_document.title if self.syllabus_document else None
            ),
            "note_document_ids": self.note_document_ids,
            "overall_coverage": self.overall_coverage,
            "covered_count": self.covered_count,
            "partial_count": self.partial_count,
            "missing_count": self.missing_count,
            "total_topics": self.total_topics,
            "method_used": self.method_used,
            "unit_summary": unit_summary,
            "created_at": self.created_at.isoformat(),
        }
        if include_topics:
            data["topics"] = [t.to_dict() for t in self.topics]
        return data


class SyllabusTopic(db.Model):
    """Stores per-topic coverage results and supporting page references."""

    __tablename__ = "syllabus_topics"

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer,
        db.ForeignKey("syllabus_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    unit_name = db.Column(db.String(200), nullable=False)
    unit_order = db.Column(db.Integer, nullable=False, default=1)
    topic_name = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="missing")
    coverage_score = db.Column(db.Float, nullable=False, default=0.0)
    matched_references = db.Column(db.JSON, nullable=False, default=list)
    recommendation = db.Column(db.Text, nullable=True)

    analysis = db.relationship("SyllabusAnalysis", back_populates="topics")

    def to_dict(self) -> dict[str, object]:
        """Serialize topic coverage details."""
        return {
            "id": self.id,
            "analysis_id": self.analysis_id,
            "unit_name": self.unit_name,
            "unit_order": self.unit_order,
            "topic_name": self.topic_name,
            "status": self.status,
            "coverage_score": self.coverage_score,
            "matched_references": self.matched_references,
            "recommendation": self.recommendation,
        }
