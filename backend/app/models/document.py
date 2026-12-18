"""StudyDocument and DocumentPage models for study material management."""

from datetime import datetime, timezone

from app.extensions import db

DOCUMENT_CATEGORIES = ("syllabus", "notes", "pyq")


class StudyDocument(db.Model):
    """Represents an uploaded study PDF associated with a user and subject."""

    __tablename__ = "study_documents"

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
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(30), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    mime_type = db.Column(db.String(100), nullable=False, default="application/pdf")
    file_size = db.Column(db.Integer, nullable=False)
    page_count = db.Column(db.Integer, nullable=False, default=0)
    extraction_status = db.Column(db.String(30), nullable=False, default="pending")
    extraction_error = db.Column(db.Text, nullable=True)
    ocr_used = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    subject = db.relationship("Subject", back_populates="documents")
    pages = db.relationship(
        "DocumentPage",
        back_populates="document",
        lazy="select",
        order_by="DocumentPage.page_number",
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_pages: bool = False) -> dict[str, object]:
        """Serialize document metadata (and optionally extracted pages)."""
        data: dict[str, object] = {
            "id": self.id,
            "user_id": self.user_id,
            "subject_id": self.subject_id,
            "subject_name": self.subject.name if self.subject else None,
            "title": self.title,
            "category": self.category,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "page_count": self.page_count,
            "extraction_status": self.extraction_status,
            "extraction_error": self.extraction_error,
            "ocr_used": self.ocr_used,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        if include_pages:
            data["pages"] = [page.to_dict() for page in self.pages]
        return data


class DocumentPage(db.Model):
    """Represents extracted text for a single page of a StudyDocument."""

    __tablename__ = "document_pages"
    __table_args__ = (
        db.UniqueConstraint("document_id", "page_number", name="uq_doc_page_number"),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("study_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number = db.Column(db.Integer, nullable=False)
    text_content = db.Column(db.Text, nullable=False, default="")
    char_count = db.Column(db.Integer, nullable=False, default=0)

    document = db.relationship("StudyDocument", back_populates="pages")

    def to_dict(self) -> dict[str, object]:
        """Serialize page text and metadata."""
        return {
            "id": self.id,
            "document_id": self.document_id,
            "page_number": self.page_number,
            "text_content": self.text_content,
            "char_count": self.char_count,
        }
