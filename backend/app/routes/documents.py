"""Protected REST APIs for uploading, previewing, downloading, and deleting study PDFs."""

import io
import os
import uuid
from flask import Blueprint, current_app, jsonify, request, send_file
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.document import DOCUMENT_CATEGORIES, DocumentPage, StudyDocument
from app.models.subject import Subject
from app.services.pdf_extractor import extract_pdf_pages
from app.services.document_storage import delete_with_documents, document_path, retry_pending_deletions

documents_bp = Blueprint("documents", __name__)

MAX_TITLE_LENGTH = 200


def _get_owned_document(document_id: int) -> StudyDocument | None:
    """Fetch a StudyDocument only if owned by the currently authenticated user."""
    return StudyDocument.query.filter_by(
        id=document_id, user_id=current_user.id
    ).first()


def _document_disk_path(doc: StudyDocument) -> str:
    """Resolve the absolute on-disk path inside the private upload directory."""
    return str(document_path(doc.user_id, doc.stored_filename))


@documents_bp.route("", methods=["GET"])
@login_required
def list_documents():
    """List the authenticated user's uploaded documents with optional filters."""
    retry_pending_deletions(current_user.id)
    base_query = StudyDocument.query.filter_by(user_id=current_user.id)
    total = base_query.count()

    query = base_query
    subject_id_raw = request.args.get("subject_id", "").strip()
    if subject_id_raw:
        try:
            subject_id = int(subject_id_raw)
        except ValueError:
            return jsonify({"error": "Invalid subject_id filter."}), 400
        query = query.filter(StudyDocument.subject_id == subject_id)

    category = request.args.get("category", "").strip().lower()
    if category:
        if category not in DOCUMENT_CATEGORIES:
            return jsonify({"error": "Invalid category filter."}), 400
        query = query.filter(StudyDocument.category == category)

    search = request.args.get("search", "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                StudyDocument.title.ilike(pattern),
                StudyDocument.original_filename.ilike(pattern),
            )
        )

    documents = query.order_by(
        StudyDocument.created_at.desc(), StudyDocument.id.desc()
    ).all()

    return (
        jsonify(
            {
                "documents": [doc.to_dict(include_pages=False) for doc in documents],
                "total": total,
            }
        ),
        200,
    )


@documents_bp.route("", methods=["POST"])
@login_required
def upload_document():
    """Validate, securely store, and extract text from an uploaded PDF document."""
    if "file" not in request.files:
        return jsonify({"error": "No PDF file provided."}), 400

    uploaded_file = request.files["file"]
    if not uploaded_file or not uploaded_file.filename:
        return jsonify({"error": "No PDF file selected."}), 400

    safe_original = secure_filename(uploaded_file.filename)
    if not safe_original or not safe_original.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files (.pdf) are allowed."}), 400

    raw_subject_id = request.form.get("subject_id", "").strip()
    if not raw_subject_id:
        return jsonify({"error": "Subject is required."}), 400
    try:
        subject_id = int(raw_subject_id)
    except ValueError:
        return jsonify({"error": "Invalid subject ID."}), 400

    subject = Subject.query.filter_by(
        id=subject_id, user_id=current_user.id
    ).with_for_update().first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    category = request.form.get("category", "").strip().lower()
    if category not in DOCUMENT_CATEGORIES:
        return (
            jsonify(
                {
                    "error": "Category must be one of: syllabus, notes, pyq.",
                }
            ),
            400,
        )

    raw_title = request.form.get("title", "").strip()
    title = raw_title or os.path.splitext(safe_original)[0] or "Untitled Document"
    if len(title) > MAX_TITLE_LENGTH:
        return (
            jsonify(
                {"error": f"Title must be {MAX_TITLE_LENGTH} characters or fewer."}
            ),
            400,
        )

    # Validate PDF magic bytes (%PDF-) to block renamed executables or invalid files
    header = uploaded_file.stream.read(5)
    uploaded_file.stream.seek(0)
    if not header.startswith(b"%PDF-"):
        return (
            jsonify({"error": "Invalid PDF file signature. Upload rejected."}),
            400,
        )

    from flask import current_app
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "uploads")
    if blocked is not None:
        return blocked

    stored_filename = f"{uuid.uuid4().hex}.pdf"
    try:
        disk_path = str(document_path(current_user.id, stored_filename))
        os.makedirs(os.path.dirname(disk_path), exist_ok=True)
    except (ValueError, OSError):
        return jsonify({"error": "Could not safely prepare upload storage."}), 500

    try:
        uploaded_file.save(disk_path)
        file_size = os.path.getsize(disk_path)
        if file_size == 0:
            os.remove(disk_path)
            return jsonify({"error": "Uploaded PDF file is empty."}), 400
        if getattr(current_user, "is_guest", False):
            max_guest_bytes = int(current_app.config.get("GUEST_MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
            if file_size > max_guest_bytes:
                os.remove(disk_path)
                return jsonify({"error": "Guest demo PDF uploads are limited to 5 MB."}), 413

        extraction = extract_pdf_pages(disk_path)

        document = StudyDocument(
            user_id=current_user.id,
            subject_id=subject.id,
            title=title,
            category=category,
            original_filename=safe_original,
            stored_filename=stored_filename,
            mime_type="application/pdf",
            file_size=file_size,
            page_count=extraction.page_count,
            extraction_status=extraction.extraction_status,
            extraction_error=extraction.extraction_error,
            ocr_used=extraction.ocr_used,
        )
        db.session.add(document)
        db.session.flush()

        for page_data in extraction.pages:
            db.session.add(
                DocumentPage(
                    document_id=document.id,
                    page_number=page_data["page_number"],
                    text_content=page_data["text_content"],
                    char_count=page_data["char_count"],
                )
            )

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Document uploaded and processed successfully.",
                    "document": document.to_dict(include_pages=True),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        if os.path.exists(disk_path):
            os.remove(disk_path)
        return jsonify({"error": "Database error occurred while saving document."}), 500
    except Exception:
        db.session.rollback()
        if os.path.exists(disk_path):
            os.remove(disk_path)
        return jsonify({"error": "Failed to process uploaded PDF."}), 500


@documents_bp.route("/<int:document_id>", methods=["GET"])
@login_required
def get_document(document_id: int):
    """Return document metadata and extracted page text for an owned document."""
    document = _get_owned_document(document_id)
    if document is None:
        return jsonify({"error": "Document not found."}), 404
    return jsonify({"document": document.to_dict(include_pages=True)}), 200


@documents_bp.route("/<int:document_id>/download", methods=["GET"])
@login_required
def download_document(document_id: int):
    """Download the original PDF file for an owned document."""
    document = _get_owned_document(document_id)
    if document is None:
        return jsonify({"error": "Document not found."}), 404

    try:
        disk_path = _document_disk_path(document)
    except ValueError:
        return jsonify({"error": "Document path is invalid."}), 400

    if not os.path.exists(disk_path):
        return jsonify({"error": "Stored PDF file is missing on server."}), 404

    with open(disk_path, "rb") as pdf_file:
        pdf_bytes = io.BytesIO(pdf_file.read())

    return send_file(
        pdf_bytes,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=document.original_filename,
    )


@documents_bp.route("/<int:document_id>/preview", methods=["GET"])
@login_required
def preview_document(document_id: int):
    """Serve the original PDF inline for in-browser preview."""
    document = _get_owned_document(document_id)
    if document is None:
        return jsonify({"error": "Document not found."}), 404

    try:
        disk_path = _document_disk_path(document)
    except ValueError:
        return jsonify({"error": "Document path is invalid."}), 400

    if not os.path.exists(disk_path):
        return jsonify({"error": "Stored PDF file is missing on server."}), 404

    with open(disk_path, "rb") as pdf_file:
        pdf_bytes = io.BytesIO(pdf_file.read())

    return send_file(
        pdf_bytes,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=document.original_filename,
    )


@documents_bp.route("/<int:document_id>", methods=["DELETE"])
@login_required
def delete_document(document_id: int):
    """Delete an owned document record and its stored PDF file."""
    document = _get_owned_document(document_id)
    if document is None:
        return jsonify({"error": "Document not found."}), 404

    subject = Subject.query.filter_by(
        id=document.subject_id, user_id=current_user.id
    ).with_for_update().first()
    document = _get_owned_document(document_id)
    if subject is None or document is None:
        return jsonify({"error": "Document not found."}), 404

    try:
        cleanup_pending = delete_with_documents(document, [document], current_user.id)
        return jsonify({"message": "Document deleted successfully.",
                        "cleanup_pending": cleanup_pending}), 200
    except (ValueError, OSError):
        return jsonify({"error": "Could not safely delete the stored document."}), 500
    except SQLAlchemyError:
        return jsonify({"error": "Database error occurred while deleting document."}), 500
