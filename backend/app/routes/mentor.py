"""Protected REST & SSE streaming APIs for the Personalized AI Academic Mentor."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify, request, stream_with_context
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models.mentor import MentorConversation, MentorMessage
from app.models.subject import Subject
from app.services import gemini_provider
from app.services.embedding_service import get_embedding_runtime_info
from app.services.mentor_context import build_mentor_context
from app.services.mentor_service import (
    deduplicate_continuation,
    get_quota_status,
    record_usage,
    stream_mentor_reply,
)

logger = logging.getLogger(__name__)
mentor_bp = Blueprint("mentor", __name__)

ALLOWED_LANGUAGES = {"auto", "en", "hi", "hinglish"}
MAX_TITLE_LEN = 180
MAX_QUERY_LEN = 4000


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _derive_title(text: str) -> str:
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return "New conversation"
    return cleaned[:72] + ("…" if len(cleaned) > 72 else "")


def _owned_conversation(conv_id: int) -> MentorConversation | None:
    return MentorConversation.query.filter_by(id=conv_id, user_id=current_user.id).first()


@mentor_bp.route("/status", methods=["GET"])
@login_required
def mentor_status():
    """Return non-secret AI Mentor status, consent state, quota, and embedding runtime."""
    return (
        jsonify(
            {
                **gemini_provider.get_gemini_config_status(),
                "saved_external_ai_consent": bool(current_user.external_ai_consent),
                "quota": get_quota_status(current_user.id),
                "embedding_runtime": get_embedding_runtime_info(),
            }
        ),
        200,
    )


@mentor_bp.route("/conversations", methods=["GET"])
@login_required
def list_conversations():
    """List authenticated user's AI Mentor conversations."""
    subject_id = request.args.get("subject_id", type=int)
    q = MentorConversation.query.filter_by(user_id=current_user.id)
    if subject_id is not None:
        subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
        if subj is None:
            return jsonify({"error": "Subject not found."}), 404
        q = q.filter_by(subject_id=subject_id)
    convs = q.order_by(MentorConversation.updated_at.desc(), MentorConversation.id.desc()).limit(100).all()
    return jsonify({"conversations": [c.to_dict(include_messages=False) for c in convs]}), 200


@mentor_bp.route("/conversations", methods=["POST"])
@login_required
def create_conversation():
    """Create a new AI Mentor conversation."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    subject_id = payload.get("subject_id")
    if subject_id is not None:
        if not isinstance(subject_id, int):
            return jsonify({"error": "subject_id must be an integer or null."}), 400
        subj = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
        if subj is None:
            return jsonify({"error": "Subject not found."}), 404

    raw_title = str(payload.get("title") or "").strip()
    title = (raw_title[:MAX_TITLE_LEN] if raw_title else "New conversation")
    lang = str(payload.get("language_preference") or "auto").strip().lower()
    if lang not in ALLOWED_LANGUAGES:
        lang = "auto"

    conv = MentorConversation(
        user_id=current_user.id,
        subject_id=subject_id,
        title=title,
        language_preference=lang,
    )
    db.session.add(conv)
    db.session.commit()
    return jsonify({"conversation": conv.to_dict(include_messages=True)}), 201


@mentor_bp.route("/conversations/<int:conv_id>", methods=["GET"])
@login_required
def get_conversation(conv_id: int):
    """Fetch a single owned conversation with its ordered messages."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    return jsonify({"conversation": conv.to_dict(include_messages=True)}), 200


@mentor_bp.route("/conversations/<int:conv_id>", methods=["PATCH"])
@login_required
def update_conversation(conv_id: int):
    """Rename or update subject/language preference of an owned conversation."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    if "title" in payload:
        title = str(payload.get("title") or "").strip()
        if not title:
            return jsonify({"error": "title cannot be empty."}), 400
        conv.title = title[:MAX_TITLE_LEN]

    if "subject_id" in payload:
        sid = payload.get("subject_id")
        if sid is None:
            conv.subject_id = None
        elif isinstance(sid, int):
            subj = Subject.query.filter_by(id=sid, user_id=current_user.id).first()
            if subj is None:
                return jsonify({"error": "Subject not found."}), 404
            conv.subject_id = sid
        else:
            return jsonify({"error": "subject_id must be an integer or null."}), 400

    if "language_preference" in payload:
        lang = str(payload.get("language_preference") or "auto").strip().lower()
        if lang not in ALLOWED_LANGUAGES:
            return jsonify({"error": "Invalid language_preference."}), 400
        conv.language_preference = lang

    conv.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"conversation": conv.to_dict(include_messages=False)}), 200


@mentor_bp.route("/conversations/<int:conv_id>", methods=["DELETE"])
@login_required
def delete_conversation(conv_id: int):
    """Delete an owned conversation and its messages."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"deleted": True, "id": conv_id}), 200


@mentor_bp.route("/conversations/<int:conv_id>/context-preview", methods=["POST"])
@login_required
def preview_context(conv_id: int):
    """Disclose exactly what RAG chunks and study-data counts would be shared for a query."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    payload = request.get_json(silent=True) or {}
    query = str(payload.get("query") or "").strip()[:MAX_QUERY_LEN]
    bundle = build_mentor_context(
        user_id=current_user.id,
        query=query,
        subject_id=conv.subject_id,
        language_preference=conv.language_preference,
    )
    return (
        jsonify(
            {
                "context_disclosure": bundle["context_disclosure"],
                "citations": bundle["citations"],
                "input_tokens_est": bundle["input_tokens_est"],
            }
        ),
        200,
    )


def _stream_turn_response(
    *,
    conv: MentorConversation,
    query: str,
    use_external_ai: bool,
    external_consent: bool,
    create_user_message: bool = True,
    replace_message: MentorMessage | None = None,
):
    user_id = current_user.id
    user_saved_consent = bool(current_user.external_ai_consent)
    prior_messages = [
        {
            "role": m.role,
            "content": m.content,
            "status": m.status,
        }
        for m in conv.messages
        if replace_message is None or m.id < replace_message.id
    ]
    intended_provider = (
        "gemini" if (use_external_ai and external_consent and user_saved_consent) else "local_extractive"
    )

    user_msg = None
    if create_user_message:
        user_msg = MentorMessage(
            conversation_id=conv.id,
            user_id=user_id,
            role="user",
            content=query,
            status="completed",
            provider_used="user",
            ai_generated=False,
        )
        db.session.add(user_msg)
        if conv.title == "New conversation" and not prior_messages:
            conv.title = _derive_title(query)
        conv.updated_at = datetime.now(timezone.utc)
        db.session.flush()

    if replace_message is not None:
        assistant_msg = replace_message
        assistant_msg.content = ""
        assistant_msg.status = "streaming"
        assistant_msg.provider_used = intended_provider
        assistant_msg.error_code = None
        assistant_msg.error_message = None
    else:
        assistant_msg = MentorMessage(
            conversation_id=conv.id,
            user_id=user_id,
            role="assistant",
            content="",
            status="streaming",
            provider_used=intended_provider,
            ai_generated=False,
        )
        db.session.add(assistant_msg)
    db.session.commit()

    conv_id = conv.id
    conv_subject_id = conv.subject_id
    conv_lang = conv.language_preference
    user_msg_dict = user_msg.to_dict() if user_msg else None
    assistant_msg_id = assistant_msg.id
    conv_title = conv.title

    def event_stream():
        citations = []
        disclosure = None
        try:
            yield _sse(
                "start",
                {
                    "conversation_id": conv_id,
                    "conversation_title": conv_title,
                    "user_message": user_msg_dict,
                    "assistant_message_id": assistant_msg_id,
                },
            )
            for evt in stream_mentor_reply(
                user_id=user_id,
                query=query,
                subject_id=conv_subject_id,
                history_messages=prior_messages,
                language_preference=conv_lang,
                use_external_ai=use_external_ai,
                external_consent=external_consent,
                user_saved_consent=user_saved_consent,
            ):
                name = evt["event"]
                data = evt["data"]
                if name == "meta":
                    citations = data.get("citations") or []
                    disclosure = data.get("context_disclosure")
                    yield _sse("meta", data)
                elif name == "status":
                    yield _sse("status", data)
                elif name == "token":
                    yield _sse("token", data)
                elif name == "done":
                    msg = db.session.get(MentorMessage, assistant_msg_id)
                    if msg is not None and msg.status != "stopped":
                        msg.content = str(data.get("content") or "")
                        msg.status = str(data.get("status") or "completed")
                        msg.provider_used = data.get("provider_used")
                        msg.model_name = data.get("model_name")
                        msg.ai_generated = bool(data.get("ai_generated"))
                        msg.citations_json = citations
                        msg.context_disclosure_json = disclosure
                        msg.error_code = data.get("error_code")
                        msg.error_message = data.get("error_message")
                        msg.input_tokens_est = int(data.get("input_tokens_est") or 0)
                        msg.output_tokens_est = int(data.get("output_tokens_est") or 0)
                        conv_row = db.session.get(MentorConversation, conv_id)
                        if conv_row is not None:
                            conv_row.updated_at = datetime.now(timezone.utc)
                        db.session.commit()
                        yield _sse(
                            "done",
                            {
                                "message": msg.to_dict(),
                                "quota": data.get("quota"),
                                "conversation_title": conv_title,
                            },
                        )
                    elif msg is not None:
                        yield _sse(
                            "done",
                            {
                                "message": msg.to_dict(),
                                "quota": data.get("quota"),
                                "conversation_title": conv_title,
                            },
                        )
        except Exception:
            logger.exception("mentor_stream_failed conv_id=%s msg_id=%s", conv_id, assistant_msg_id)
            db.session.rollback()
            msg = db.session.get(MentorMessage, assistant_msg_id)
            if msg is not None and msg.status == "streaming":
                msg.status = "failed"
                msg.error_code = "stream_error"
                msg.error_message = "Mentor stream interrupted unexpectedly. Please click Retry."
                if not msg.content:
                    msg.content = "Sorry, I hit an unexpected error while generating this reply. Please click Retry."
                db.session.commit()
                yield _sse(
                    "done",
                    {
                        "message": msg.to_dict(),
                        "quota": get_quota_status(user_id),
                        "conversation_title": conv_title,
                    },
                )
            else:
                yield _sse(
                    "error",
                    {"error": "Mentor stream interrupted unexpectedly. Please click Retry."},
                )

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@mentor_bp.route("/conversations/<int:conv_id>/messages", methods=["POST"])
@login_required
@limiter.limit("20 per minute")
def send_message(conv_id: int):
    """Send a student message and stream the AI Mentor reply via SSE."""
    from app.services.guest_service import check_guest_quota

    blocked = check_guest_quota(current_user, "mentor_messages")
    if blocked is not None:
        return blocked

    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    query = str(payload.get("content") or "").strip()
    if not query:
        return jsonify({"error": "Message content is required."}), 400
    if len(query) > MAX_QUERY_LEN:
        return jsonify({"error": f"Message exceeds maximum length of {MAX_QUERY_LEN} characters."}), 400

    use_external_ai = payload.get("use_external_ai", True)
    external_consent = payload.get("external_consent", False)
    if type(use_external_ai) is not bool or type(external_consent) is not bool:
        return jsonify({"error": "use_external_ai and external_consent must be booleans."}), 400

    return _stream_turn_response(
        conv=conv,
        query=query,
        use_external_ai=use_external_ai,
        external_consent=external_consent,
        create_user_message=True,
    )


@mentor_bp.route("/conversations/<int:conv_id>/messages/<int:msg_id>/stop", methods=["POST"])
@login_required
def stop_message(conv_id: int, msg_id: int):
    """Persist partial assistant text and mark generation stopped."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    msg = MentorMessage.query.filter_by(id=msg_id, conversation_id=conv.id, user_id=current_user.id, role="assistant").first()
    if msg is None:
        return jsonify({"error": "Message not found."}), 404
    payload = request.get_json(silent=True) or {}
    partial = payload.get("partial_content")
    if isinstance(partial, str) and partial.strip():
        msg.content = partial
    msg.status = "stopped"
    conv.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"message": msg.to_dict()}), 200


@mentor_bp.route("/conversations/<int:conv_id>/messages/<int:msg_id>/retry", methods=["POST"])
@login_required
@limiter.limit("15 per minute")
def retry_message(conv_id: int, msg_id: int):
    """Retry generating an assistant message using the preceding user prompt."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    assistant_msg = MentorMessage.query.filter_by(
        id=msg_id, conversation_id=conv.id, user_id=current_user.id, role="assistant"
    ).first()
    if assistant_msg is None:
        return jsonify({"error": "Assistant message not found."}), 404

    prev_user = (
        MentorMessage.query.filter(
            MentorMessage.conversation_id == conv.id,
            MentorMessage.user_id == current_user.id,
            MentorMessage.role == "user",
            MentorMessage.id < assistant_msg.id,
        )
        .order_by(MentorMessage.id.desc())
        .first()
    )
    if prev_user is None:
        return jsonify({"error": "No preceding student message found to retry."}), 400

    payload = request.get_json(silent=True) or {}
    use_external_ai = payload.get("use_external_ai", True)
    external_consent = payload.get("external_consent", False)
    if type(use_external_ai) is not bool or type(external_consent) is not bool:
        return jsonify({"error": "use_external_ai and external_consent must be booleans."}), 400

    return _stream_turn_response(
        conv=conv,
        query=prev_user.content,
        use_external_ai=use_external_ai,
        external_consent=external_consent,
        create_user_message=False,
        replace_message=assistant_msg,
    )


@mentor_bp.route("/conversations/<int:conv_id>/messages/<int:msg_id>/continue", methods=["POST"])
@login_required
@limiter.limit("15 per minute")
def continue_message(conv_id: int, msg_id: int):
    """Continue a truncated assistant response seamlessly without duplicating text."""
    conv = _owned_conversation(conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    assistant_msg = MentorMessage.query.filter_by(
        id=msg_id, conversation_id=conv.id, user_id=current_user.id, role="assistant"
    ).first()
    if assistant_msg is None:
        return jsonify({"error": "Assistant message not found."}), 404
    if not (assistant_msg.content or "").strip():
        return jsonify({"error": "Cannot continue an empty message."}), 400

    payload = request.get_json(silent=True) or {}
    external_consent = payload.get("external_consent", False)
    if type(external_consent) is not bool:
        return jsonify({"error": "external_consent must be a boolean."}), 400
    if not (external_consent and current_user.external_ai_consent):
        return jsonify({"error": "Saved and explicit external AI consent are required to continue."}), 403
    if not gemini_provider.is_gemini_configured():
        return jsonify({"error": "Gemini is not configured on the server."}), 503

    quota = get_quota_status(current_user.id)
    if quota["remaining_today"] <= 0 or quota["global_remaining_today"] <= 0:
        return jsonify({"error": "Daily request quota reached. Please try again tomorrow."}), 429

    existing_text = assistant_msg.content
    tail = existing_text[-1200:]
    prev_user = (
        MentorMessage.query.filter(
            MentorMessage.conversation_id == conv.id,
            MentorMessage.user_id == current_user.id,
            MentorMessage.role == "user",
            MentorMessage.id < assistant_msg.id,
        )
        .order_by(MentorMessage.id.desc())
        .first()
    )
    orig_q = prev_user.content if prev_user else "the student's question"
    user_id = current_user.id
    conv_id_val = conv.id
    conv_title = conv.title
    assistant_msg_id = assistant_msg.id
    model_name = gemini_provider.get_gemini_model()

    assistant_msg.status = "streaming"
    assistant_msg.error_code = None
    assistant_msg.error_message = None
    db.session.commit()

    def event_stream():
        accumulated: list[str] = []
        stream_meta: dict[str, object] = {}
        try:
            yield _sse(
                "start",
                {
                    "conversation_id": conv_id_val,
                    "conversation_title": conv_title,
                    "assistant_message_id": assistant_msg_id,
                    "continuing": True,
                },
            )
            yield _sse("status", {"stage": "generating"})
            system_instruction = (
                "Continue the previous academic answer seamlessly from where it stopped. "
                "Do NOT repeat any previous sentences, headings, or greetings. "
                "Maintain the exact same language (English/Hindi/Hinglish) and Markdown style."
            )
            prompt = (
                f"Original question: {orig_q}\n\n"
                f"End of previous response:\n{tail}\n\n"
                "Continue strictly from the exact point where the response ended:"
            )
            for chunk in gemini_provider.stream_text_with_timeouts(
                system_instruction=system_instruction,
                prompt=prompt,
                model=model_name,
                meta_out=stream_meta,
            ):
                accumulated.append(chunk)
                yield _sse("token", {"delta": chunk})

            merged = deduplicate_continuation(existing_text, "".join(accumulated))
            finish_reason = str(stream_meta.get("finish_reason") or "").upper()
            is_truncated = finish_reason == "MAX_TOKENS"
            out_tokens = max(1, len("".join(accumulated)) // 4)
            record_usage(user_id, max(1, len(prompt) // 4), out_tokens)

            msg = db.session.get(MentorMessage, assistant_msg_id)
            if msg is not None and msg.status != "stopped":
                msg.content = merged
                msg.status = "completed"
                msg.ai_generated = True
                msg.provider_used = "gemini"
                msg.model_name = model_name
                msg.error_code = "truncated" if is_truncated else None
                msg.error_message = (
                    "Response reached the output limit again. Click Continue Generating to finish it."
                    if is_truncated
                    else None
                )
                msg.output_tokens_est = int(msg.output_tokens_est or 0) + out_tokens
                db.session.commit()
                yield _sse(
                    "done",
                    {
                        "message": msg.to_dict(),
                        "quota": get_quota_status(user_id),
                        "conversation_title": conv_title,
                    },
                )
        except Exception as exc:
            db.session.rollback()
            err = gemini_provider.classify_gemini_error(exc)
            msg = db.session.get(MentorMessage, assistant_msg_id)
            if msg is not None:
                msg.content = deduplicate_continuation(existing_text, "".join(accumulated)) if accumulated else existing_text
                msg.status = "completed"
                msg.error_code = "truncated"
                msg.error_message = f"Continuation interrupted ({err.code}). You can click Continue Generating again."
                db.session.commit()
                yield _sse(
                    "done",
                    {
                        "message": msg.to_dict(),
                        "quota": get_quota_status(user_id),
                        "conversation_title": conv_title,
                    },
                )

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
