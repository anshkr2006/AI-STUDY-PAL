"""Protected REST API Blueprint for managing student subjects."""

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models.subject import Subject
from app.services.document_storage import delete_with_documents

subjects_bp = Blueprint("subjects", __name__)

MAX_NAME_LENGTH = 150
MAX_CODE_LENGTH = 40
MAX_SEMESTER_LENGTH = 50
MAX_DESCRIPTION_LENGTH = 2000


def _validate_optional_str(
    payload: dict,
    field: str,
    max_len: int,
    label: str,
    errors: dict[str, str],
) -> str | None:
    """Validate an optional string field, normalizing blank strings to None."""
    if field not in payload or payload[field] is None:
        return None
    val = payload[field]
    if not isinstance(val, str):
        errors[field] = f"{label} must be a string."
        return None
    cleaned = val.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        errors[field] = f"{label} must be {max_len} characters or fewer."
        return None
    return cleaned


def _get_owned_subject(subject_id: int) -> Subject | None:
    """Fetch a subject only if it belongs to the currently authenticated user."""
    return Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()


@subjects_bp.route("", methods=["GET"])
@login_required
def list_subjects():
    """List the authenticated user's subjects with optional search and semester filters."""
    search = request.args.get("search", "").strip()
    semester = request.args.get("semester", "").strip()

    base_query = Subject.query.filter_by(user_id=current_user.id)
    total = base_query.count()

    query = base_query
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Subject.name.ilike(pattern),
                Subject.subject_code.ilike(pattern),
            )
        )
    if semester:
        query = query.filter(Subject.semester == semester)

    subjects = query.order_by(Subject.created_at.desc(), Subject.id.desc()).all()
    semesters = sorted(
        {
            row[0]
            for row in base_query.with_entities(Subject.semester).distinct().all()
            if row[0]
        }
    )

    return (
        jsonify(
            {
                "subjects": [s.to_dict() for s in subjects],
                "total": total,
                "semesters": semesters,
            }
        ),
        200,
    )


@subjects_bp.route("", methods=["POST"])
@login_required
def create_subject():
    """Create a new subject owned by the authenticated user."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "subjects")
    if blocked is not None:
        return blocked

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    errors: dict[str, str] = {}
    raw_name = payload.get("name")
    if not isinstance(raw_name, str) or not raw_name.strip():
        errors["name"] = "Subject name is required."
    elif len(raw_name.strip()) > MAX_NAME_LENGTH:
        errors["name"] = f"Subject name must be {MAX_NAME_LENGTH} characters or fewer."

    subject_code = _validate_optional_str(
        payload, "subject_code", MAX_CODE_LENGTH, "Subject code", errors
    )
    semester = _validate_optional_str(
        payload, "semester", MAX_SEMESTER_LENGTH, "Semester", errors
    )
    description = _validate_optional_str(
        payload, "description", MAX_DESCRIPTION_LENGTH, "Description", errors
    )

    if errors:
        return jsonify({"error": "Invalid input.", "details": errors}), 400

    try:
        subject = Subject(
            user_id=current_user.id,
            name=raw_name.strip(),
            subject_code=subject_code,
            semester=semester,
            description=description,
        )
        db.session.add(subject)
        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Subject created successfully.",
                    "subject": subject.to_dict(),
                }
            ),
            201,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while creating subject."}), 500


@subjects_bp.route("/<int:subject_id>", methods=["GET"])
@login_required
def get_subject(subject_id: int):
    """Return a single subject owned by the authenticated user."""
    subject = _get_owned_subject(subject_id)
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404
    return jsonify({"subject": subject.to_dict()}), 200


@subjects_bp.route("/<int:subject_id>", methods=["PATCH"])
@login_required
def update_subject(subject_id: int):
    """Update an existing subject owned by the authenticated user."""
    subject = _get_owned_subject(subject_id)
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    allowed_fields = {"name", "subject_code", "semester", "description"}
    if not any(field in payload for field in allowed_fields):
        return jsonify({"error": "At least one updatable field must be provided."}), 400

    errors: dict[str, str] = {}

    if "name" in payload:
        raw_name = payload.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            errors["name"] = "Subject name is required."
        elif len(raw_name.strip()) > MAX_NAME_LENGTH:
            errors["name"] = (
                f"Subject name must be {MAX_NAME_LENGTH} characters or fewer."
            )

    subject_code = subject.subject_code
    if "subject_code" in payload:
        subject_code = _validate_optional_str(
            payload, "subject_code", MAX_CODE_LENGTH, "Subject code", errors
        )

    semester = subject.semester
    if "semester" in payload:
        semester = _validate_optional_str(
            payload, "semester", MAX_SEMESTER_LENGTH, "Semester", errors
        )

    description = subject.description
    if "description" in payload:
        description = _validate_optional_str(
            payload, "description", MAX_DESCRIPTION_LENGTH, "Description", errors
        )

    if errors:
        return jsonify({"error": "Invalid input.", "details": errors}), 400

    try:
        if "name" in payload:
            subject.name = payload["name"].strip()
        subject.subject_code = subject_code
        subject.semester = semester
        subject.description = description

        db.session.commit()
        return (
            jsonify(
                {
                    "message": "Subject updated successfully.",
                    "subject": subject.to_dict(),
                }
            ),
            200,
        )
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while updating subject."}), 500


@subjects_bp.route("/<int:subject_id>", methods=["DELETE"])
@login_required
def delete_subject(subject_id: int):
    """Delete a subject owned by the authenticated user."""
    subject = Subject.query.filter_by(
        id=subject_id, user_id=current_user.id
    ).with_for_update().first()
    if subject is None:
        return jsonify({"error": "Subject not found."}), 404

    try:
        from app.models.mistake import MistakeOccurrence, MistakeRecord, MistakeRetrySession

        m_ids = [
            row[0]
            for row in db.session.query(MistakeRecord.id).filter_by(subject_id=subject.id).all()
        ]
        if m_ids:
            MistakeRetrySession.query.filter(MistakeRetrySession.mistake_id.in_(m_ids)).delete(synchronize_session=False)
            MistakeOccurrence.query.filter(MistakeOccurrence.mistake_id.in_(m_ids)).delete(synchronize_session=False)
            MistakeRecord.query.filter(MistakeRecord.id.in_(m_ids)).delete(synchronize_session=False)
        from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
        AdaptiveSessionItem.query.filter_by(subject_id=subject.id).delete(synchronize_session=False)
        AdaptiveSession.query.filter_by(subject_id=subject.id).update({"subject_id": None}, synchronize_session=False)
        cleanup_pending = delete_with_documents(subject, subject.documents, current_user.id)
        return jsonify({"message": "Subject deleted successfully.",
                        "cleanup_pending": cleanup_pending}), 200
    except (ValueError, OSError):
        return jsonify({"error": "Could not safely delete the subject documents."}), 500
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "Database error occurred while deleting subject."}), 500
