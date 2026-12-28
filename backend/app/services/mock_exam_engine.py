"""Centralized Mock Exam Generation, Timer, Privacy & Grading Engine (Phase 8E).

Reuses existing authoritative services without duplicating logic:
- quiz_generator.generate_grounded_mcqs & validate_mcq_payload
- evidence_selector.select_explanatory_evidence
- viva_engine.evaluate_viva_answer (offline rubric-based descriptive evaluation)
- mistake_service.compute_question_fingerprint (deduplication & safe Mistake Notebook sync)
- exam_priority_engine.compute_exam_priorities (weakness / survival prioritization)
- topic_matcher.score_topic_similarity (canonical topic matching)

No background scheduler is assumed; expired attempts are finalized lazily and
idempotently on subsequent read/write access using server UTC timestamps.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Any

from app.extensions import db
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeOccurrence, MistakeRecord
from app.models.mock_exam import (
    MOCK_EXAM_MODES,
    MockExam,
    MockExamAttempt,
    MockExamQuestion,
    MockExamResponse,
    MockExamSection,
)
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizQuestionBank
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.evidence_selector import select_explanatory_evidence
from app.services.exam_priority_engine import compute_exam_priorities
from app.services.mistake_service import compute_question_fingerprint
from app.services.quiz_generator import generate_grounded_mcqs, validate_mcq_payload
from app.services.academic_answer_evaluator import evaluate_academic_answer

MAX_DESCRIPTIVE_LENGTH = 6000


class MockExamValidationError(ValueError):
    """Raised when exam configuration or state transition is invalid."""


class MockExamExpiredError(Exception):
    """Raised when modifying an attempt after its server-side expiry deadline."""


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    return now.replace(tzinfo=timezone.utc) if now.tzinfo is None else now.astimezone(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _load_explanatory_pages(user_id: int, subject_id: int) -> list[dict[str, object]]:
    rows = (
        db.session.query(DocumentPage, StudyDocument)
        .join(StudyDocument, DocumentPage.document_id == StudyDocument.id)
        .filter(
            StudyDocument.user_id == user_id,
            StudyDocument.subject_id == subject_id,
            StudyDocument.extraction_status == "completed",
            StudyDocument.category != "syllabus",
        )
        .order_by(DocumentPage.document_id.asc(), DocumentPage.page_number.asc())
        .all()
    )
    return [
        {
            "document_id": doc.id,
            "document_title": doc.title,
            "category": doc.category,
            "page_number": page.page_number,
            "text_content": (page.text_content or "").strip(),
        }
        for page, doc in rows
        if (page.text_content or "").strip()
    ]


def analyze_university_pattern(user_id: int, subject_id: int) -> dict[str, Any]:
    """Summarize actual historical PYQ pattern evidence without inventing missing structure."""
    analyses = (
        PyqAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
        .order_by(PyqAnalysis.created_at.desc(), PyqAnalysis.id.desc())
        .all()
    )
    if not analyses:
        return {
            "has_evidence": False,
            "papers_count": 0,
            "questions_count": 0,
            "known_marks_count": 0,
            "unknown_marks_count": 0,
            "marks_distribution": {},
            "note": (
                "No analyzed PYQ papers found for this subject. University Pattern uses an "
                "editable approximate pattern until papers are uploaded and analyzed."
            ),
        }

    latest = analyses[0]
    qs = PyqQuestion.query.filter_by(analysis_id=latest.id).all()
    raw_q_by_doc: dict[object, list[str]] = {}
    for q in qs:
        raw_doc = q.document_id if q.document_id is not None else (q.document_title or "unknown")
        raw_q_by_doc.setdefault(raw_doc, []).append(re.sub(r"\s+", " ", (q.question_text or "").strip().lower()[:140]))
    sig_to_doc: dict[frozenset[str], object] = {}
    doc_alias: dict[object, object] = {}
    for raw_doc, qlist in raw_q_by_doc.items():
        sig = frozenset(qlist)
        if sig not in sig_to_doc:
            sig_to_doc[sig] = raw_doc
        doc_alias[raw_doc] = sig_to_doc[sig]

    paper_ids = {doc_alias[q.document_id if q.document_id is not None else (q.document_title or "unknown")] for q in qs}
    dist: dict[str, int] = {}
    qtype_dist: dict[str, int] = {"objective": 0, "descriptive": 0}
    has_choices = False
    or_alternative_count = 0
    known = 0
    unknown = 0
    seen_q: set[tuple[object, str]] = set()
    dup_count = 0
    for q in qs:
        canon_doc = doc_alias[q.document_id if q.document_id is not None else (q.document_title or "unknown")]
        key = (canon_doc, re.sub(r"\s+", " ", (q.question_text or "").strip().lower()[:140]))
        if key in seen_q:
            dup_count += 1
            continue
        seen_q.add(key)
        qt_low = (q.question_text or "").lower()
        is_or = bool(" or " in qt_low or "either" in qt_low or "attempt any" in qt_low)
        if is_or:
            has_choices = True
            or_alternative_count += 1
        if q.marks is not None:
            known += 1
            if not is_or:
                m_val = float(q.marks)
                k = str(int(m_val)) if m_val.is_integer() else str(round(m_val, 1))
                dist[k] = dist.get(k, 0) + 1
                qtype_dist["objective" if m_val <= 2 else "descriptive"] += 1
        else:
            unknown += 1
    unique_qs = len(seen_q)
    complete = len(paper_ids) >= 2 and unique_qs >= 4 and known >= max(2, unique_qs // 2)
    return {
        "has_evidence": unique_qs > 0,
        "is_complete": complete,
        "papers_count": len(paper_ids),
        "questions_count": unique_qs,
        "duplicate_questions_ignored": dup_count,
        "known_marks_count": known,
        "unknown_marks_count": unknown,
        "marks_distribution": dist,
        "question_type_distribution": qtype_dist,
        "has_internal_choices": has_choices,
        "or_alternative_count": or_alternative_count,
        "note": (
            f"Derived from {len(paper_ids)} distinct paper(s) ({unique_qs} unique questions, {known} with known marks"
            + (f", {dup_count} duplicate ignored" if dup_count else "")
            + "). "
            + (
                "Internal-choice (OR) alternatives detected — descriptive sections in University Pattern mode pair OR alternatives with single-option grading. "
                if has_choices
                else ""
            )
            + (
                "Historical patterns are approximate and editable (not an official university format)."
                if complete
                else "Pattern evidence is incomplete; adjust section counts and marks manually before starting."
            )
        ),
    }


def _resolve_target_topics(
    user_id: int,
    subject_id: int,
    mode: str,
    selected_units: list[str] | None = None,
    selected_topics: list[str] | None = None,
) -> tuple[list[tuple[str, str | None]], dict[str, Any]]:
    """Return ordered list of (canonical_topic, unit_name) pairs for the requested mode."""
    unit_map: dict[str, str | None] = {}
    syllabus_topics: list[tuple[str, str | None]] = []
    latest_syl = (
        SyllabusAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .first()
    )
    if latest_syl:
        for t in SyllabusTopic.query.filter_by(analysis_id=latest_syl.id).all():
            name = (t.topic_name or "").strip()
            if name:
                unit_map[name] = t.unit_name
                syllabus_topics.append((name, t.unit_name))

    if mode in ("weakness_based", "survival_mock"):
        prio = compute_exam_priorities(user_id, subject_id=subject_id)
        ordered = [(t["canonical_topic"], t.get("unit_name") or unit_map.get(t["canonical_topic"])) for t in prio["topics"]]
        if ordered:
            if selected_topics:
                st = {x.strip().lower() for x in selected_topics if x.strip()}
                filtered = [pair for pair in ordered if pair[0].lower() in st]
                if filtered:
                    return filtered, {"source": "exam_priority_filtered"}
            return ordered, {"source": "exam_priority"}

    if selected_topics:
        cleaned = [x.strip() for x in selected_topics if isinstance(x, str) and x.strip()]
        if cleaned:
            return [(t, unit_map.get(t)) for t in dict.fromkeys(cleaned)], {"source": "custom_topics"}

    if selected_units and syllabus_topics:
        su = {u.strip().lower() for u in selected_units if isinstance(u, str) and u.strip()}
        matched = [(t, u) for t, u in syllabus_topics if (u or "").lower() in su]
        if matched:
            return matched, {"source": "selected_units"}

    if syllabus_topics:
        return syllabus_topics, {"source": "syllabus"}

    # Fallback to topics appearing in question bank for this subject
    bank_topics = [
        (r[0], None)
        for r in db.session.query(QuizQuestionBank.topic_name)
        .filter_by(user_id=user_id, subject_id=subject_id)
        .distinct()
        .all()
        if r[0]
    ]
    return bank_topics, {"source": "question_bank"}


def _validate_config(payload: dict[str, Any]) -> dict[str, Any]:
    mode = str(payload.get("mode") or "full_syllabus").strip().lower()
    if mode not in MOCK_EXAM_MODES:
        raise MockExamValidationError(f"Invalid exam mode '{mode}'.")

    try:
        duration_minutes = int(payload.get("duration_minutes", 45))
    except (TypeError, ValueError) as exc:
        raise MockExamValidationError("duration_minutes must be a valid integer.") from exc
    if not (5 <= duration_minutes <= 360):
        raise MockExamValidationError("duration_minutes must be between 5 and 360 minutes.")

    difficulty = str(payload.get("difficulty") or "mixed").strip().lower()
    if difficulty not in ("easy", "medium", "hard", "mixed"):
        raise MockExamValidationError("difficulty must be easy, medium, hard, or mixed.")

    def _non_neg_int(key: str, default: int) -> int:
        try:
            v = int(payload.get(key, default))
        except (TypeError, ValueError) as exc:
            raise MockExamValidationError(f"{key} must be a valid integer.") from exc
        if v < 0 or v > 40:
            raise MockExamValidationError(f"{key} must be between 0 and 40.")
        return v

    def _pos_float(key: str, default: float) -> float:
        try:
            v = float(payload.get(key, default))
        except (TypeError, ValueError) as exc:
            raise MockExamValidationError(f"{key} must be a valid number.") from exc
        if v <= 0 or v > 50:
            raise MockExamValidationError(f"{key} must be greater than 0 and at most 50.")
        return round(v, 2)

    mcq_count = _non_neg_int("mcq_count", 5)
    short_count = _non_neg_int("short_count", 2)
    long_count = _non_neg_int("long_count", 0)
    if mcq_count + short_count + long_count <= 0:
        raise MockExamValidationError("Request at least one MCQ, short-answer, or long-answer question.")

    mcq_marks = _pos_float("mcq_marks", 1.0)
    short_marks = _pos_float("short_marks", 3.0)
    long_marks = _pos_float("long_marks", 6.0)

    neg_enabled = bool(payload.get("negative_marking_enabled", False))
    try:
        neg_penalty = float(payload.get("negative_mark_penalty", 0.25 if neg_enabled else 0.0))
    except (TypeError, ValueError) as exc:
        raise MockExamValidationError("negative_mark_penalty must be a valid number.") from exc
    if neg_penalty < 0:
        raise MockExamValidationError("negative_mark_penalty cannot be negative.")
    if neg_enabled and neg_penalty > mcq_marks:
        raise MockExamValidationError("negative_mark_penalty cannot exceed marks per MCQ.")
    if not neg_enabled:
        neg_penalty = 0.0

    selected_units = payload.get("selected_units") if isinstance(payload.get("selected_units"), list) else []
    selected_topics = payload.get("selected_topics") if isinstance(payload.get("selected_topics"), list) else []

    return {
        "mode": mode,
        "title": str(payload.get("title") or "").strip()[:190],
        "duration_minutes": duration_minutes,
        "difficulty": difficulty,
        "mcq_count": mcq_count,
        "short_count": short_count,
        "long_count": long_count,
        "mcq_marks": mcq_marks,
        "short_marks": short_marks,
        "long_marks": long_marks,
        "negative_marking_enabled": neg_enabled,
        "negative_mark_penalty": round(neg_penalty, 2),
        "score_floor_zero": bool(payload.get("score_floor_zero", True)),
        "selected_units": selected_units,
        "selected_topics": selected_topics,
        "confirm_adjusted": bool(payload.get("confirm_adjusted", False)),
    }


def _collect_mcq_candidates(
    user_id: int,
    subject_id: int,
    topics: list[tuple[str, str | None]],
    pages: list[dict[str, object]],
    requested: int,
    difficulty: str,
    seen_fps: set[str],
) -> list[dict[str, Any]]:
    if requested <= 0:
        return []
    out: list[dict[str, Any]] = []
    topic_filter_lower = {t.lower() for t, _ in topics}
    unit_by_lower = {t.lower(): u for t, u in topics}

    # 1. Validated manual question bank entries first
    bank_rows = QuizQuestionBank.query.filter_by(user_id=user_id, subject_id=subject_id).all()
    for q in bank_rows:
        if len(out) >= requested:
            break
        if topic_filter_lower and (q.topic_name or "").strip().lower() not in topic_filter_lower:
            continue
        if difficulty != "mixed" and (q.difficulty or "medium").lower() != difficulty:
            continue
        if validate_mcq_payload(
            {"question_text": q.question_text, "options": q.options, "correct_index": q.correct_index}
        ):
            continue
        fp = compute_question_fingerprint(
            subject_id=subject_id,
            canonical_topic=q.topic_name or "",
            question_text=q.question_text,
            correct_answer_text=str(q.options[int(q.correct_index)]),
        )
        if fp in seen_fps:
            continue
        seen_fps.add(fp)
        out.append(
            {
                "question_type": "mcq",
                "canonical_topic": q.topic_name,
                "unit_name": unit_by_lower.get((q.topic_name or "").strip().lower()),
                "difficulty": q.difficulty or "medium",
                "question_text": q.question_text,
                "options": list(q.options),
                "correct_index": int(q.correct_index),
                "model_answer": q.options[int(q.correct_index)],
                "explanation": q.explanation or "",
                "source_reference": {"document_title": "Question Bank", "evidence_type": "manual_bank"},
                "fingerprint": fp,
                "source_question_id": q.id,
            }
        )

    # 2. Grounded PDF-only generation via shared quiz_generator.py
    if len(out) < requested and pages and topics:
        gen_diff = "medium" if difficulty == "mixed" else difficulty
        per_topic = max(1, (requested - len(out) + len(topics) - 1) // len(topics))
        for t_name, u_name in topics:
            if len(out) >= requested:
                break
            mcqs = generate_grounded_mcqs(t_name, gen_diff, per_topic, pages)
            for m in mcqs:
                if len(out) >= requested:
                    break
                if validate_mcq_payload(m):
                    continue
                opts = list(m["options"])  # type: ignore[arg-type]
                fp = compute_question_fingerprint(
                    subject_id=subject_id,
                    canonical_topic=t_name,
                    question_text=str(m["question_text"]),
                    correct_answer_text=str(opts[int(m["correct_index"])]),
                )
                if fp in seen_fps:
                    continue
                seen_fps.add(fp)
                out.append(
                    {
                        "question_type": "mcq",
                        "canonical_topic": t_name,
                        "unit_name": u_name,
                        "difficulty": gen_diff,
                        "question_text": str(m["question_text"]),
                        "options": opts,
                        "correct_index": int(m["correct_index"]),  # type: ignore[arg-type]
                        "model_answer": opts[int(m["correct_index"])],  # type: ignore[arg-type]
                        "explanation": str(m.get("explanation") or ""),
                        "source_reference": m.get("source_reference")
                        or {"document_title": "Uploaded Notes", "evidence_type": "explanatory_notes"},
                        "fingerprint": fp,
                        "source_question_id": None,
                    }
                )
    return out


def _collect_descriptive_candidates(
    subject_id: int,
    topics: list[tuple[str, str | None]],
    pages: list[dict[str, object]],
    requested: int,
    q_type: str,
    difficulty: str,
    seen_fps: set[str],
) -> list[dict[str, Any]]:
    if requested <= 0 or not pages or not topics:
        return []
    out: list[dict[str, Any]] = []
    for t_name, u_name in topics:
        if len(out) >= requested:
            break
        ev_list = select_explanatory_evidence(
            topic_name=t_name,
            document_pages=pages,
            max_results=2,
            max_sentences=6 if q_type == "long" else 4,
            min_relevance=0.14,
        )
        if not ev_list:
            continue
        ev = ev_list[0]
        if q_type == "short":
            prompt = f"Briefly explain the core principle and significance of {t_name} based on your lecture notes."
        else:
            prompt = (
                f"Provide a structured explanation of {t_name}, covering key concepts, how the mechanism works, "
                "and any relevant comparison or application."
            )
        fp = compute_question_fingerprint(
            subject_id=subject_id,
            canonical_topic=t_name,
            question_text=f"{q_type}:{prompt}",
            correct_answer_text=str(ev["excerpt"])[:120],
        )
        if fp in seen_fps:
            continue
        seen_fps.add(fp)
        out.append(
            {
                "question_type": q_type,
                "canonical_topic": t_name,
                "unit_name": u_name,
                "difficulty": "medium" if difficulty == "mixed" else difficulty,
                "question_text": prompt,
                "options": None,
                "correct_index": None,
                "model_answer": str(ev["excerpt"]),
                "explanation": "Graded offline against your uploaded explanatory notes (estimated educational assessment).",
                "rubric_json": {
                    "type": q_type,
                    "dimensions": (
                        ["Key concepts", "Accuracy", "Clarity"]
                        if q_type == "short"
                        else ["Key concepts", "Mechanism", "Reasoning & comparison", "Contradictions"]
                    ),
                },
                "source_reference": {
                    "document_title": ev["document_title"],
                    "page_number": ev["page_number"],
                    "evidence_type": ev["evidence_type"],
                },
                "fingerprint": fp,
                "source_question_id": None,
            }
        )
    return out


def preview_mock_exam(user_id: int, subject: Subject, payload: dict[str, Any]) -> dict[str, Any]:
    """Assemble and validate candidate mock exam questions WITHOUT persisting to DB."""
    cfg = _validate_config(payload)
    pages = _load_explanatory_pages(user_id, subject.id)
    topics, topic_meta = _resolve_target_topics(
        user_id, subject.id, cfg["mode"], cfg["selected_units"], cfg["selected_topics"]
    )
    pattern = analyze_university_pattern(user_id, subject.id)

    seen_fps: set[str] = set()
    mcqs = _collect_mcq_candidates(user_id, subject.id, topics, pages, cfg["mcq_count"], cfg["difficulty"], seen_fps)
    shorts = _collect_descriptive_candidates(subject.id, topics, pages, cfg["short_count"], "short", cfg["difficulty"], seen_fps)
    longs = _collect_descriptive_candidates(subject.id, topics, pages, cfg["long_count"], "long", cfg["difficulty"], seen_fps)

    req_total = cfg["mcq_count"] + cfg["short_count"] + cfg["long_count"]
    avail_total = len(mcqs) + len(shorts) + len(longs)
    shortfall = avail_total < req_total

    total_marks = round(
        len(mcqs) * cfg["mcq_marks"] + len(shorts) * cfg["short_marks"] + len(longs) * cfg["long_marks"], 2
    )
    return {
        "config": cfg,
        "subject_id": subject.id,
        "subject_name": subject.name,
        "topic_source": topic_meta["source"],
        "pattern_evidence": pattern,
        "requested": {
            "mcq": cfg["mcq_count"],
            "short": cfg["short_count"],
            "long": cfg["long_count"],
            "total": req_total,
        },
        "available": {
            "mcq": len(mcqs),
            "short": len(shorts),
            "long": len(longs),
            "total": avail_total,
        },
        "has_shortfall": shortfall,
        "total_marks": total_marks,
        "_candidates": {"mcq": mcqs, "short": shorts, "long": longs},
    }


def create_and_start_mock_exam(
    user_id: int,
    subject: Subject,
    payload: dict[str, Any],
    *,
    now: datetime | None = None,
) -> tuple[MockExam, MockExamAttempt]:
    """Create immutable MockExam snapshot and start a server-authoritative timed attempt."""
    assembled = preview_mock_exam(user_id, subject, payload)
    cfg = assembled["config"]
    if assembled["available"]["total"] == 0:
        raise MockExamValidationError(
            "No eligible questions could be generated from your uploaded materials or question bank. "
            "Upload explanatory lecture notes or add validated questions first."
        )
    if assembled["has_shortfall"] and not cfg["confirm_adjusted"]:
        raise MockExamValidationError(
            f"SHORTFALL: Requested {assembled['requested']['total']} questions but only "
            f"{assembled['available']['total']} grounded questions are available. "
            "Confirm the adjusted exam configuration before starting."
        )

    cands = assembled["_candidates"]
    mode_label = cfg["mode"].replace("_", " ").title()
    title = cfg["title"] or f"{subject.name} — {mode_label} Mock"

    exam = MockExam(
        user_id=user_id,
        subject_id=subject.id,
        subject_name_snapshot=subject.name,
        title=title,
        mode=cfg["mode"],
        difficulty=cfg["difficulty"],
        duration_minutes=cfg["duration_minutes"],
        total_marks=assembled["total_marks"],
        negative_marking_enabled=cfg["negative_marking_enabled"],
        negative_mark_penalty=cfg["negative_mark_penalty"],
        score_floor_zero=cfg["score_floor_zero"],
        config_json={
            "requested": assembled["requested"],
            "available": assembled["available"],
            "has_shortfall": assembled["has_shortfall"],
            "topic_source": assembled["topic_source"],
            "pattern_evidence": assembled["pattern_evidence"],
        },
    )
    db.session.add(exam)
    db.session.flush()

    has_or_pattern = bool(
        cfg["mode"] in ("university_pattern", "pattern")
        and (assembled.get("pattern_evidence") or {}).get("has_internal_choices")
    )
    order_q = 1
    order_s = 1
    adjusted_total_marks = 0.0
    for q_type, label, mpq in (
        ("mcq", "Section A — Multiple Choice Questions", cfg["mcq_marks"]),
        ("short", "Section B — Short Descriptive Answers", cfg["short_marks"]),
        ("long", "Section C — Long Descriptive Answers", cfg["long_marks"]),
    ):
        items = cands[q_type]
        if not items:
            continue
        or_pair_indices = set()
        if has_or_pattern and q_type in ("short", "long") and len(items) >= 2:
            or_pair_indices = {0, 1}
        sec_effective_count = len(items) - (1 if or_pair_indices else 0)
        sec_marks = round(sec_effective_count * mpq, 2)
        adjusted_total_marks = round(adjusted_total_marks + sec_marks, 2)
        sec = MockExamSection(
            exam_id=exam.id,
            order_index=order_s,
            name=label,
            question_type=q_type,
            marks_per_question=mpq,
            total_marks=sec_marks,
        )
        db.session.add(sec)
        db.session.flush()
        order_s += 1

        for idx_it, it in enumerate(items):
            rubric = dict(it.get("rubric_json") or {})
            if idx_it in or_pair_indices:
                rubric["or_group_id"] = f"or-{q_type}-1"
                rubric["or_label"] = "Option A" if idx_it == 0 else "Option B"
            db.session.add(
                MockExamQuestion(
                    exam_id=exam.id,
                    section_id=sec.id,
                    order_index=order_q,
                    question_type=q_type,
                    canonical_topic=it["canonical_topic"],
                    unit_name=it["unit_name"],
                    difficulty=it["difficulty"],
                    marks=mpq,
                    question_text=it["question_text"],
                    options=it["options"],
                    correct_index=it["correct_index"],
                    model_answer=it["model_answer"],
                    explanation=it["explanation"],
                    rubric_json=rubric or None,
                    source_reference=it["source_reference"],
                    fingerprint=it["fingerprint"],
                    source_question_id=it["source_question_id"],
                )
            )
            order_q += 1

    exam.total_marks = adjusted_total_marks

    start_ts = _utc_now(now)
    attempt = MockExamAttempt(
        exam_id=exam.id,
        user_id=user_id,
        status="in_progress",
        started_at=start_ts,
        expires_at=start_ts + timedelta(minutes=cfg["duration_minutes"]),
    )
    db.session.add(attempt)
    db.session.commit()
    return exam, attempt


def _sync_objective_mistakes(attempt: MockExamAttempt, exam: MockExam) -> None:
    """Idempotently record wrong OBJECTIVE (MCQ) answers into Mistake Notebook.

    Uncertain offline descriptive grading is NEVER auto-logged as confirmed mistakes.
    """
    if attempt.mistakes_synced or exam.subject_id is None:
        return
    for r in attempt.responses:
        q = r.question
        if not q or q.question_type != "mcq":
            continue
        if r.selected_index is None or r.is_correct is not False:
            continue
        existing = MistakeRecord.query.filter_by(
            user_id=attempt.user_id,
            subject_id=exam.subject_id,
            fingerprint=q.fingerprint,
        ).first()
        now = _utc_now()
        if existing:
            existing.mistake_count += 1
            existing.last_incorrect_at = now
            existing.last_selected_index = r.selected_index
            existing.last_selected_text = q.options[r.selected_index] if q.options and 0 <= r.selected_index < len(q.options) else None
            if existing.status == "resolved":
                existing.status = "unresolved"
                existing.consecutive_correct_retries = 0
            rec = existing
        else:
            rec = MistakeRecord(
                user_id=attempt.user_id,
                subject_id=exam.subject_id,
                canonical_topic=q.canonical_topic,
                fingerprint=q.fingerprint,
                original_question_id=q.source_question_id,
                question_text=q.question_text,
                options=q.options or [],
                correct_index=int(q.correct_index or 0),
                correct_answer_text=(q.options or [""])[int(q.correct_index or 0)],
                explanation=q.explanation or "",
                source_reference=q.source_reference,
                last_selected_index=r.selected_index,
                last_selected_text=q.options[r.selected_index] if q.options and 0 <= r.selected_index < len(q.options) else None,
                mistake_count=1,
                status="unresolved",
                first_incorrect_at=now,
                last_incorrect_at=now,
            )
            db.session.add(rec)
            db.session.flush()
        db.session.add(
            MistakeOccurrence(
                mistake_id=rec.id,
                user_id=attempt.user_id,
                occurrence_type="quiz_incorrect",
                selected_index=r.selected_index,
                selected_text=q.options[r.selected_index] if q.options and 0 <= r.selected_index < len(q.options) else None,
                is_correct=False,
                created_at=now,
            )
        )
    attempt.mistakes_synced = True


def finalize_attempt(
    attempt_id: str,
    user_id: int,
    *,
    reason: str = "submitted",
    now: datetime | None = None,
) -> MockExamAttempt | None:
    """Idempotently grade and finalize an attempt with row-level lock on PostgreSQL."""
    cur_now = _utc_now(now)
    q = MockExamAttempt.query.filter_by(id=attempt_id, user_id=user_id)
    if db.engine.dialect.name == "postgresql":
        q = q.populate_existing().with_for_update()
    attempt = q.first()
    if attempt is None:
        return None
    if attempt.status in ("submitted", "expired"):
        return attempt

    exam = attempt.exam
    resp_by_qid = {r.question_id: r for r in attempt.responses}

    total_earned = 0.0
    neg_total = 0.0
    mcq_total = 0
    mcq_attempted = 0
    mcq_correct = 0
    desc_earned = 0.0
    desc_max = 0.0
    pending_review_marks = 0.0
    topic_stats: dict[str, dict[str, float]] = {}
    unit_stats: dict[str, dict[str, float]] = {}

    # Resolve OR-group selections so only 1 permitted alternative per group is scored & counted in max marks
    or_groups: dict[str, list[MockExamQuestion]] = {}
    for question in exam.questions:
        rub = question.rubric_json if isinstance(question.rubric_json, dict) else {}
        og = rub.get("or_group_id")
        if og:
            or_groups.setdefault(str(og), []).append(question)

    chosen_or_qid: dict[str, int] = {}
    for og, grp_qs in or_groups.items():
        # Prefer explicit or_selected, else first answered, else first question in group
        picked = next(
            (q.id for q in grp_qs if resp_by_qid.get(q.id) and resp_by_qid[q.id].grading_status == "or_selected"),
            None,
        )
        if picked is None:
            picked = next(
                (
                    q.id
                    for q in grp_qs
                    if resp_by_qid.get(q.id)
                    and (resp_by_qid[q.id].selected_index is not None or (resp_by_qid[q.id].descriptive_text or "").strip())
                ),
                grp_qs[0].id,
            )
        chosen_or_qid[og] = picked

    or_excluded_marks = 0.0
    for question in exam.questions:
        resp = resp_by_qid.get(question.id)
        if resp is None:
            resp = MockExamResponse(attempt_id=attempt.id, question_id=question.id)
            db.session.add(resp)
            resp_by_qid[question.id] = resp

        rub = question.rubric_json if isinstance(question.rubric_json, dict) else {}
        og = rub.get("or_group_id")
        if og and chosen_or_qid.get(str(og)) != question.id:
            or_excluded_marks += float(question.marks)
            resp.is_correct = None
            resp.awarded_marks = 0.0
            resp.negative_deducted = 0.0
            resp.grading_status = "skipped_or_alternative"
            continue

        t_b = topic_stats.setdefault(question.canonical_topic, {"earned": 0.0, "max": 0.0})
        t_b["max"] += float(question.marks)
        u_key = question.unit_name or "General"
        u_b = unit_stats.setdefault(u_key, {"earned": 0.0, "max": 0.0})
        u_b["max"] += float(question.marks)

        if question.question_type == "mcq":
            mcq_total += 1
            if resp.selected_index is None:
                resp.is_correct = None
                resp.awarded_marks = 0.0
                resp.negative_deducted = 0.0
                resp.grading_status = "unattempted"
            else:
                mcq_attempted += 1
                if int(resp.selected_index) == int(question.correct_index or 0):
                    mcq_correct += 1
                    resp.is_correct = True
                    resp.awarded_marks = round(float(question.marks), 2)
                    resp.negative_deducted = 0.0
                    resp.grading_status = "graded_objective"
                    total_earned += float(question.marks)
                    t_b["earned"] += float(question.marks)
                    u_b["earned"] += float(question.marks)
                else:
                    penalty = float(exam.negative_mark_penalty) if exam.negative_marking_enabled else 0.0
                    resp.is_correct = False
                    resp.awarded_marks = round(-penalty, 2)
                    resp.negative_deducted = round(penalty, 2)
                    resp.grading_status = "graded_objective"
                    total_earned -= penalty
                    neg_total += penalty
                    t_b["earned"] -= penalty
                    u_b["earned"] -= penalty
        else:
            desc_max += float(question.marks)
            ans_text = (resp.descriptive_text or "").strip()
            if not ans_text:
                resp.awarded_marks = 0.0
                resp.negative_deducted = 0.0
                resp.grading_status = "unattempted"
                resp.feedback_json = {"note": "No answer submitted."}
            elif not (question.model_answer or "").strip():
                resp.awarded_marks = None
                resp.grading_status = "insufficient_evidence"
                pending_review_marks += float(question.marks)
                resp.feedback_json = {
                    "note": "Insufficient explanatory evidence to assign an automated grade; pending self-review."
                }
            else:
                # Single shared semantic & relationship-aware evaluator (reused across Viva & Mock Exams)
                ev = evaluate_academic_answer(
                    student_answer=ans_text,
                    reference_answer=question.model_answer,
                    topic_name=question.canonical_topic,
                    question_text=question.question_text,
                )
                score_10 = float(ev.get("score") or 0.0)
                ratio = max(0.0, min(1.0, score_10 / 10.0))
                awarded = round(ratio * float(question.marks), 2)

                covered_clean = list(ev.get("covered_concepts") or [])
                missing_clean = list(ev.get("missing_concepts") or [])
                required_clean = list(ev.get("required_concepts") or [])
                max_m = float(question.marks)
                sem_s = float(ev.get("semantic_score") or ratio)
                cov_s = float(ev.get("concept_coverage") or ratio)
                contradict = bool(ev.get("contradiction_detected"))
                contradictions = list(ev.get("contradictions") or [])
                stuffing = bool(ev.get("keyword_stuffing_detected"))

                k_marks = round(max_m * 0.45 * min(1.0, cov_s), 2)
                m_marks = round(max_m * 0.35 * min(1.0, sem_s), 2)
                r_marks = round(max(0.0, awarded - k_marks - m_marks), 2)

                resp.awarded_marks = awarded
                resp.negative_deducted = 0.0
                resp.grading_status = "estimated_offline"
                resp.feedback_json = {
                    "estimated_label": "Estimated offline educational assessment",
                    "evidence_sufficiency": "partial" if ev.get("uncertainty") else "sufficient",
                    "question_intent": ev.get("question_intent") or "explain",
                    "score_out_of_10": score_10,
                    "required_concepts": required_clean[:6],
                    "covered_concepts": covered_clean[:6],
                    "missing_concepts": missing_clean[:5],
                    "rubric_breakdown": [
                        {"dimension": "Key concepts", "awarded": k_marks, "max": round(max_m * 0.45, 2)},
                        {"dimension": "Mechanism & alignment", "awarded": m_marks, "max": round(max_m * 0.35, 2)},
                        {"dimension": "Reasoning & completeness", "awarded": r_marks, "max": round(max_m * 0.20, 2)},
                    ],
                    "suggested_improvement": (
                        contradictions[0]
                        if contradictions
                        else (
                            f"Also mention: {', '.join(missing_clean[:3])}."
                            if missing_clean
                            else "Clear and well-aligned with the uploaded reference notes."
                        )
                    ),
                    "feedback": ev.get("feedback") or "",
                    "contradiction_detected": contradict,
                    "contradictions": contradictions,
                    "keyword_stuffing_detected": stuffing,
                }
                desc_earned += awarded
                total_earned += awarded
                t_b["earned"] += awarded
                u_b["earned"] += awarded

    if exam.score_floor_zero:
        total_earned = max(0.0, total_earned)

    included_max_marks = sum(
        float(q.marks)
        for q in exam.questions
        if not (
            isinstance(q.rubric_json, dict)
            and q.rubric_json.get("or_group_id")
            and chosen_or_qid.get(str(q.rubric_json.get("or_group_id"))) != q.id
        )
    )
    max_marks = round(max(0.0, included_max_marks), 2)
    gradable_max_marks = round(max(0.0, max_marks - pending_review_marks), 2)
    attempted_total = mcq_attempted + sum(
        1 for q in exam.questions if q.question_type != "mcq" and (resp_by_qid[q.id].descriptive_text or "").strip()
    )
    time_used_sec = max(0, int((min(cur_now, _as_utc(attempt.expires_at) or cur_now) - (_as_utc(attempt.started_at) or cur_now)).total_seconds()))

    attempt.status = "expired" if reason == "expired" else "submitted"
    attempt.submitted_at = cur_now
    attempt.result_summary = {
        "total_earned_marks": round(total_earned, 2),
        "maximum_marks": max_marks,
        "gradable_max_marks": gradable_max_marks,
        "marks_percent": round((total_earned / gradable_max_marks) * 100.0, 1) if gradable_max_marks > 0 else None,
        "negative_marks_deducted": round(neg_total, 2),
        "score_floor_zero": exam.score_floor_zero,
        "total_questions": len(exam.questions),
        "attempted_questions": attempted_total,
        "unattempted_questions": max(0, len(exam.questions) - attempted_total),
        "attempt_rate_percent": round((attempted_total / len(exam.questions)) * 100.0, 1) if exam.questions else 0.0,
        "mcq_total": mcq_total,
        "mcq_attempted": mcq_attempted,
        "mcq_correct": mcq_correct,
        "objective_accuracy_percent": round((mcq_correct / mcq_attempted) * 100.0, 1) if mcq_attempted > 0 else None,
        "estimated_descriptive_marks": round(desc_earned, 2),
        "descriptive_max_marks": round(desc_max, 2),
        "pending_review_marks": round(pending_review_marks, 2),
        "time_used_seconds": time_used_sec,
        "formula": "Final = max(0, MCQ_correct*marks - MCQ_wrong*penalty + est_descriptive)"
        if exam.score_floor_zero
        else "Final = MCQ_correct*marks - MCQ_wrong*penalty + est_descriptive",
        "topic_breakdown": [
            {"topic": k, "earned": round(v["earned"], 2), "max": round(v["max"], 2)}
            for k, v in sorted(topic_stats.items())
        ],
        "unit_breakdown": [
            {"unit": k, "earned": round(v["earned"], 2), "max": round(v["max"], 2)}
            for k, v in sorted(unit_stats.items())
        ],
        "section_breakdown": [
            {
                "section_name": s.name,
                "question_type": s.question_type,
                "total_marks": round(float(s.total_marks), 2),
                "earned_marks": round(
                    sum(float(resp_by_qid[q.id].awarded_marks or 0.0) for q in exam.questions if q.section_id == s.id),
                    2,
                ),
            }
            for s in exam.sections
        ],
    }

    db.session.flush()
    _sync_objective_mistakes(attempt, exam)
    db.session.commit()
    return attempt


def check_and_finalize_if_expired(
    attempt: MockExamAttempt,
    *,
    now: datetime | None = None,
) -> MockExamAttempt:
    """Lazy idempotent server-authoritative expiry check on access."""
    cur_now = _utc_now(now)
    if attempt.status == "in_progress" and cur_now >= (_as_utc(attempt.expires_at) or cur_now):
        res = finalize_attempt(attempt.id, attempt.user_id, reason="expired", now=cur_now)
        return res or attempt
    return attempt


def serialize_attempt_detail(attempt: MockExamAttempt) -> dict[str, Any]:
    """Serialize active (privacy-safe) or review (full) attempt detail."""
    exam = attempt.exam
    is_final = attempt.status in ("submitted", "expired")
    resp_map = {r.question_id: r for r in attempt.responses}
    questions_out = []
    for q in exam.questions:
        q_dict = q.to_review_dict() if is_final else q.to_active_dict()
        r = resp_map.get(q.id)
        q_dict["response"] = (
            (r.to_review_dict() if is_final else r.to_active_dict())
            if r is not None
            else {
                "question_id": q.id,
                "selected_index": None,
                "descriptive_text": "",
                "marked_for_review": False,
                "revision_seq": 0,
                "active_seconds_est": 0,
                "saved_at": None,
            }
        )
        questions_out.append(q_dict)

    return {
        "attempt": attempt.to_summary_dict(),
        "exam": exam.to_summary_dict(),
        "questions": questions_out,
    }


def save_attempt_response(
    attempt_id: str,
    user_id: int,
    question_id: int,
    payload: dict[str, Any],
    *,
    now: datetime | None = None,
) -> tuple[MockExamResponse, bool]:
    """Autosave one response with expiry check and stale revision_seq protection.

    Returns (response, accepted). If revision_seq < stored revision_seq, returns (existing, False).
    """
    cur_now = _utc_now(now)
    attempt = MockExamAttempt.query.filter_by(id=attempt_id, user_id=user_id).first()
    if attempt is None:
        raise MockExamValidationError("NOT_FOUND")
    attempt = check_and_finalize_if_expired(attempt, now=cur_now)
    if attempt.status != "in_progress":
        raise MockExamExpiredError("This examination has already ended.")

    question = MockExamQuestion.query.filter_by(id=question_id, exam_id=attempt.exam_id).first()
    if question is None:
        raise MockExamValidationError("QUESTION_NOT_FOUND")

    resp = MockExamResponse.query.filter_by(attempt_id=attempt.id, question_id=question.id).first()
    if resp is None:
        resp = MockExamResponse(attempt_id=attempt.id, question_id=question.id, revision_seq=0)
        db.session.add(resp)
        db.session.flush()

    incoming_seq = payload.get("revision_seq")
    if incoming_seq is not None:
        try:
            seq_val = int(incoming_seq)
        except (TypeError, ValueError) as exc:
            raise MockExamValidationError("revision_seq must be an integer.") from exc
        if seq_val < resp.revision_seq:
            return resp, False
        resp.revision_seq = seq_val
    else:
        resp.revision_seq += 1

    if "selected_index" in payload:
        sel = payload.get("selected_index")
        if sel is None:
            resp.selected_index = None
        else:
            try:
                sel_i = int(sel)
            except (TypeError, ValueError) as exc:
                raise MockExamValidationError("selected_index must be an integer or null.") from exc
            if question.question_type == "mcq" and not (0 <= sel_i <= 3):
                raise MockExamValidationError("selected_index must be between 0 and 3.")
            resp.selected_index = sel_i

    if "descriptive_text" in payload:
        txt = payload.get("descriptive_text")
        if txt is None:
            resp.descriptive_text = ""
        else:
            s_txt = str(txt)
            if len(s_txt) > MAX_DESCRIPTIVE_LENGTH:
                raise MockExamValidationError(f"Answer text exceeds {MAX_DESCRIPTIVE_LENGTH} characters.")
            resp.descriptive_text = s_txt

    rub = question.rubric_json if isinstance(question.rubric_json, dict) else {}
    og = rub.get("or_group_id")
    has_answer = resp.selected_index is not None or bool((resp.descriptive_text or "").strip())
    if og and (payload.get("or_selected") or has_answer):
        resp.grading_status = "or_selected"
        for sib_q in MockExamQuestion.query.filter_by(exam_id=attempt.exam_id).all():
            if sib_q.id == question.id:
                continue
            sib_rub = sib_q.rubric_json if isinstance(sib_q.rubric_json, dict) else {}
            if sib_rub.get("or_group_id") == og:
                sib_resp = MockExamResponse.query.filter_by(attempt_id=attempt.id, question_id=sib_q.id).first()
                if sib_resp is not None and sib_resp.grading_status == "or_selected":
                    sib_resp.grading_status = "or_standby"

    if "marked_for_review" in payload:
        resp.marked_for_review = bool(payload.get("marked_for_review"))

    if "active_seconds_est" in payload:
        try:
            secs = max(0, min(36000, int(payload.get("active_seconds_est") or 0)))
            resp.active_seconds_est = max(resp.active_seconds_est or 0, secs)
        except (TypeError, ValueError):
            pass

    resp.saved_at = cur_now
    attempt.last_saved_at = cur_now
    db.session.commit()
    return resp, True
