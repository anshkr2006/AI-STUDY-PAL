"""Read-only Academic Evidence & Exam Readiness Aggregation Engine (Phase 8F.1 / 8F.1A).

Strictly read-only:
- Performs ZERO database writes, lazy finalizations, mistake syncs, or AI calls.
- Scoped strictly to (user_id, subject_id) with ownership verification.
- Reuses authoritative domain helpers:
  - weakness_engine.classify_mastery_status (Single Source of Truth for mastery)
  - adaptive_learning.build_topic_learning_profiles (Combined quiz + non-retry adaptive)
  - exam_priority_engine.aggregate_pyq_evidence (Deduplicated PYQ evidence)
  - mistake_service.compute_question_fingerprint (Content-level question identity)
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from sqlalchemy.orm import joinedload

from app.models.adaptive import AdaptiveSession, AdaptiveSessionItem
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeRecord, MistakeRetrySession
from app.models.mock_exam import MockExam, MockExamAttempt, MockExamResponse
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard, RevisionLog
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.adaptive_learning import (
    STALE_DAYS_THRESHOLD,
    build_topic_learning_profiles,
)
from app.services.exam_priority_engine import aggregate_pyq_evidence
from app.services.learning_insights import (
    build_preparation_summary,
    compute_learning_trends,
    generate_learning_insights,
    select_recommended_action,
)
from app.services.mistake_service import compute_question_fingerprint
from app.services.weakness_engine import (
    MIN_QUESTIONS_FOR_STRONG,
    classify_mastery_status,
)

_OR_ALTERNATIVE_RE = re.compile(
    r"\b(?:either|or\s+explain|or\s+write|or\s+derive|\bor\b)\b",
    re.IGNORECASE,
)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    utc_dt = _as_utc(dt)
    return utc_dt.isoformat() if utc_dt is not None else None


def _analyze_question_identity_and_first_response(
    *,
    user_id: int,
    subject_id: int,
    canon_topics: list[str],
    topic_lookup_fn: Any,
) -> dict[str, Any]:
    """Verify distinct question identities, answered exposures, and first-response diagnostics.

    Strictly read-only. Never treats missing question payloads as verified distinct evidence.
    """
    quiz_attempts = (
        QuizAttempt.query.options(
            joinedload(QuizAttempt.responses).joinedload(QuizResponse.question)
        )
        .filter_by(user_id=user_id, subject_id=subject_id, status="submitted")
        .all()
    )

    overall_all_fps: set[str] = set()
    overall_ans_fps: set[str] = set()
    by_topic_all_fps: dict[str, set[str]] = {}
    by_topic_ans_fps: dict[str, set[str]] = {}

    unverifiable_answered_overall = 0
    unverifiable_answered_by_topic: dict[str, int] = {}
    aggregate_only_presented_overall = 0
    aggregate_only_presented_by_topic: dict[str, int] = {}
    has_aggregate_only_attempts = False

    # Per distinct answered fingerprint -> list of (timestamp_or_None, is_correct)
    overall_obs: dict[str, list[tuple[datetime | None, bool]]] = {}
    by_topic_obs: dict[str, dict[str, list[tuple[datetime | None, bool]]]] = {}
    comparable_batches: list[dict[str, Any]] = []

    for att in quiz_attempts:
        canon_topic = topic_lookup_fn(att.topic_name, canon_topics)
        if not att.responses:
            if (att.total_questions or 0) > 0:
                has_aggregate_only_attempts = True
                aggregate_only_presented_overall += int(att.total_questions or 0)
                aggregate_only_presented_by_topic[canon_topic] = (
                    aggregate_only_presented_by_topic.get(canon_topic, 0) + int(att.total_questions or 0)
                )
            continue

        att_dt = _as_utc(att.submitted_at or att.created_at)
        batch_answered = 0
        batch_correct = 0
        for resp in att.responses:
            qb = resp.question
            is_answered = resp.selected_index is not None and resp.is_correct is not None
            if is_answered:
                batch_answered += 1
                if resp.is_correct:
                    batch_correct += 1
            fp: str | None = None
            if qb is not None and qb.question_text and qb.options and 0 <= qb.correct_index < len(qb.options):
                fp = compute_question_fingerprint(
                    subject_id=subject_id,
                    canonical_topic=canon_topic,
                    question_text=qb.question_text,
                    correct_answer_text=qb.options[qb.correct_index],
                )

            if fp is None:
                if is_answered:
                    unverifiable_answered_overall += 1
                    unverifiable_answered_by_topic[canon_topic] = (
                        unverifiable_answered_by_topic.get(canon_topic, 0) + 1
                    )
                continue

            overall_all_fps.add(fp)
            by_topic_all_fps.setdefault(canon_topic, set()).add(fp)
            if is_answered:
                overall_ans_fps.add(fp)
                by_topic_ans_fps.setdefault(canon_topic, set()).add(fp)
                overall_obs.setdefault(fp, []).append((att_dt, bool(resp.is_correct)))
                by_topic_obs.setdefault(canon_topic, {}).setdefault(fp, []).append(
                    (att_dt, bool(resp.is_correct))
                )
        if batch_answered > 0 and att_dt is not None:
            comparable_batches.append(
                {
                    "canonical_topic": canon_topic,
                    "difficulty": (att.difficulty or "medium").lower(),
                    "answered_count": batch_answered,
                    "correct_count": batch_correct,
                    "submitted_at": att_dt.isoformat(),
                }
            )

    adaptive_items = (
        AdaptiveSessionItem.query.join(
            AdaptiveSession, AdaptiveSessionItem.session_id == AdaptiveSession.id
        )
        .filter(
            AdaptiveSession.user_id == user_id,
            AdaptiveSessionItem.subject_id == subject_id,
            AdaptiveSessionItem.submitted_at.isnot(None),
        )
        .all()
    )

    excluded_identical_retries = 0
    for item in adaptive_items:
        if item.is_identical_retry:
            excluded_identical_retries += 1
            continue

        canon_topic = topic_lookup_fn(item.canonical_topic, canon_topics)
        is_answered = item.selected_index is not None and item.is_correct is not None

        fp: str | None = None
        if (
            item.question_text
            and item.options
            and 0 <= int(item.correct_index or 0) < len(item.options)
        ):
            fp = compute_question_fingerprint(
                subject_id=subject_id,
                canonical_topic=canon_topic,
                question_text=item.question_text,
                correct_answer_text=item.options[int(item.correct_index)],
            )
        elif item.fingerprint:
            fp = str(item.fingerprint)

        if fp is None:
            if is_answered:
                unverifiable_answered_overall += 1
                unverifiable_answered_by_topic[canon_topic] = (
                    unverifiable_answered_by_topic.get(canon_topic, 0) + 1
                )
            continue

        item_dt = _as_utc(item.submitted_at)
        overall_all_fps.add(fp)
        by_topic_all_fps.setdefault(canon_topic, set()).add(fp)
        if is_answered:
            overall_ans_fps.add(fp)
            by_topic_ans_fps.setdefault(canon_topic, set()).add(fp)
            overall_obs.setdefault(fp, []).append((item_dt, bool(item.is_correct)))
            by_topic_obs.setdefault(canon_topic, {}).setdefault(fp, []).append(
                (item_dt, bool(item.is_correct))
            )

    def _summarize_obs(obs_map: dict[str, list[tuple[datetime | None, bool]]]) -> dict[str, Any]:
        verified_fr = 0
        fr_correct = 0
        ambiguous_fr = 0
        ambiguous_latest = 0
        distinct_latest_correct = 0
        verified_answered_obs = 0
        verified_answered_correct_obs = 0
        for _fp, entries in obs_map.items():
            verified_answered_obs += len(entries)
            verified_answered_correct_obs += sum(1 for _, ok in entries if ok)
            if any(dt is None for dt, _ in entries):
                outcomes = {ok for _, ok in entries}
                if len(entries) == 1 or len(outcomes) == 1:
                    verified_fr += 1
                    if entries[0][1]:
                        fr_correct += 1
                        distinct_latest_correct += 1
                else:
                    ambiguous_fr += 1
                    ambiguous_latest += 1
                continue

            entries_sorted = sorted(entries, key=lambda pair: pair[0])  # type: ignore[arg-type]
            t0 = entries_sorted[0][0]
            earliest_outcomes = {ok for dt, ok in entries_sorted if dt == t0}
            if len(earliest_outcomes) > 1:
                ambiguous_fr += 1
            else:
                verified_fr += 1
                if next(iter(earliest_outcomes)):
                    fr_correct += 1

            t_last = entries_sorted[-1][0]
            latest_outcomes = {ok for dt, ok in entries_sorted if dt == t_last}
            if len(latest_outcomes) > 1:
                ambiguous_latest += 1
            elif next(iter(latest_outcomes)):
                distinct_latest_correct += 1

        fr_acc = round((fr_correct / verified_fr) * 100.0, 1) if verified_fr > 0 else None
        ver_ans_acc = (
            round((verified_answered_correct_obs / verified_answered_obs) * 100.0, 1)
            if verified_answered_obs > 0
            else None
        )
        return {
            "verified_first_response_count": verified_fr,
            "first_response_correct_count": fr_correct,
            "first_response_ambiguous_count": ambiguous_fr,
            "latest_response_ambiguous_count": ambiguous_latest,
            "first_response_accuracy_percent": fr_acc,
            "distinct_latest_correct_count": distinct_latest_correct,
            "verified_answered_count": verified_answered_obs,
            "verified_answered_correct_count": verified_answered_correct_obs,
            "verified_answered_accuracy_percent": ver_ans_acc,
        }

    overall_fr = _summarize_obs(overall_obs)
    by_topic_fr = {t: _summarize_obs(m) for t, m in by_topic_obs.items()}

    return {
        "overall_distinct_count": len(overall_all_fps),
        "overall_distinct_answered_count": len(overall_ans_fps),
        "by_topic_distinct": {k: len(v) for k, v in by_topic_all_fps.items()},
        "by_topic_distinct_answered": {k: len(v) for k, v in by_topic_ans_fps.items()},
        "unverifiable_answered_overall": unverifiable_answered_overall,
        "unverifiable_answered_by_topic": unverifiable_answered_by_topic,
        "aggregate_only_presented_overall": aggregate_only_presented_overall,
        "aggregate_only_presented_by_topic": aggregate_only_presented_by_topic,
        "has_aggregate_only_attempts": has_aggregate_only_attempts,
        "excluded_identical_retries": excluded_identical_retries,
        "overall_first_response": overall_fr,
        "by_topic_first_response": by_topic_fr,
        "comparable_batches": comparable_batches,
    }


def _build_syllabus_coverage(
    user_id: int,
    subject_id: int,
) -> tuple[dict[str, Any], list[str], dict[str, float]]:
    latest = (
        SyllabusAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .first()
    )
    if latest is None:
        return (
            {
                "analyzed": False,
                "total_topics": 0,
                "covered_topics": 0,
                "partial_topics": 0,
                "missing_topics": 0,
                "overall_percent": None,
            },
            [],
            {},
        )

    topics = (
        SyllabusTopic.query.filter_by(analysis_id=latest.id)
        .order_by(SyllabusTopic.unit_order.asc(), SyllabusTopic.id.asc())
        .all()
    )
    canon_topics: list[str] = []
    seen_canon: set[str] = set()
    cov_map: dict[str, float] = {}
    scores: list[float] = []
    covered = 0
    partial = 0
    missing = 0

    for t in topics:
        name = (t.topic_name or "").strip()
        if not name:
            continue
        if name not in seen_canon:
            seen_canon.add(name)
            canon_topics.append(name)
        if t.status == "covered":
            covered += 1
        elif t.status == "partial":
            partial += 1
        elif t.status == "missing":
            missing += 1
        if t.coverage_score is not None:
            sc = float(t.coverage_score)
            scores.append(sc)
            cov_map[name] = sc

    overall_pct = (
        round((sum(scores) / len(scores)) * 100.0, 1)
        if scores
        else (round(float(latest.overall_coverage), 1) if latest.overall_coverage is not None else None)
    )

    return (
        {
            "analyzed": True,
            "total_topics": len(canon_topics),
            "covered_topics": covered,
            "partial_topics": partial,
            "missing_topics": missing,
            "overall_percent": overall_pct,
        },
        canon_topics,
        cov_map,
    )


def _build_mistakes_summary(user_id: int, subject_id: int) -> dict[str, Any]:
    records = MistakeRecord.query.filter_by(user_id=user_id, subject_id=subject_id).all()
    return {
        "total": len(records),
        "unresolved": sum(1 for r in records if r.status == "unresolved"),
        "improving": sum(1 for r in records if r.status == "improving"),
        "resolved": sum(1 for r in records if r.status == "resolved"),
        "repeated": sum(1 for r in records if int(r.mistake_count or 0) >= 2),
        # Reopened events cannot be reliably reconstructed because MistakeRecord.status is overwritten in place.
        "reopened_count": None,
    }


def _build_revision_summary(user_id: int, subject_id: int, eval_now: datetime) -> dict[str, Any]:
    today = eval_now.date()
    cards = RevisionCard.query.filter_by(user_id=user_id, subject_id=subject_id).all()
    overdue = sum(1 for c in cards if c.next_review_date is not None and c.next_review_date < today)
    due_today = sum(1 for c in cards if c.next_review_date is not None and c.next_review_date == today)
    due_cards = overdue + due_today

    review_count = (
        RevisionLog.query.join(RevisionCard, RevisionLog.card_id == RevisionCard.id)
        .filter(
            RevisionLog.user_id == user_id,
            RevisionCard.user_id == user_id,
            RevisionCard.subject_id == subject_id,
        )
        .count()
    )
    last_rev_dt = max(
        (_as_utc(c.last_reviewed_at) for c in cards if c.last_reviewed_at is not None),
        default=None,
    )
    return {
        "total_cards": len(cards),
        "due_cards": due_cards,
        "overdue_cards": overdue,
        "due_today_cards": due_today,
        "review_count": review_count,
        "last_reviewed_at": _iso(last_rev_dt),
    }


def _build_mock_exams_summary(user_id: int, subject_id: int, eval_now: datetime) -> dict[str, Any]:
    """Read-only mock examination summary. Never calls finalize_attempt or check_and_finalize_if_expired."""
    attempts = (
        MockExamAttempt.query.join(MockExam, MockExamAttempt.exam_id == MockExam.id)
        .filter(
            MockExamAttempt.user_id == user_id,
            MockExam.user_id == user_id,
            MockExam.subject_id == subject_id,
        )
        .all()
    )

    finalized: list[MockExamAttempt] = []
    active_count = 0
    expired_pending_count = 0

    for att in attempts:
        if att.status in ("submitted", "expired"):
            finalized.append(att)
        elif att.status == "in_progress":
            exp = _as_utc(att.expires_at)
            if exp is not None and eval_now >= exp:
                expired_pending_count += 1
            else:
                active_count += 1

    finalized.sort(
        key=lambda a: (
            _as_utc(a.submitted_at or a.started_at) or datetime.min.replace(tzinfo=timezone.utc),
            str(a.id),
        ),
        reverse=True,
    )

    if not finalized:
        return {
            "finalized_attempts": 0,
            "active_attempts": active_count,
            "expired_pending_finalization_count": expired_pending_count,
            "latest_finalized_attempt_at": None,
            "latest_total_earned_marks": None,
            "latest_maximum_marks": None,
            "latest_marks_percent": None,
            "latest_total_questions": None,
            "latest_attempted_questions": None,
            "latest_attempt_rate_percent": None,
            "latest_objective_total": None,
            "latest_objective_attempted": None,
            "latest_objective_correct": None,
            "latest_objective_wrong": None,
            "latest_blank_objective": None,
            "latest_objective_accuracy_percent": None,
            "latest_negative_deducted": None,
            "latest_estimated_descriptive_marks": None,
            "latest_descriptive_max_marks": None,
            "pending_descriptive_reviews": 0,
            "pending_review_marks": None,
            "descriptive_is_estimated": False,
        }

    latest = finalized[0]
    rs = latest.result_summary if isinstance(latest.result_summary, dict) else {}

    pending_desc_reviews = (
        MockExamResponse.query.filter_by(
            attempt_id=latest.id,
            grading_status="insufficient_evidence",
        ).count()
    )

    mcq_total = rs.get("mcq_total")
    mcq_attempted = rs.get("mcq_attempted")
    mcq_correct = rs.get("mcq_correct")
    mcq_wrong = (
        max(0, int(mcq_attempted) - int(mcq_correct))
        if mcq_attempted is not None and mcq_correct is not None
        else None
    )
    blank_obj = (
        max(0, int(mcq_total) - int(mcq_attempted))
        if mcq_total is not None and mcq_attempted is not None
        else None
    )
    desc_max = rs.get("descriptive_max_marks")

    return {
        "finalized_attempts": len(finalized),
        "active_attempts": active_count,
        "expired_pending_finalization_count": expired_pending_count,
        "latest_finalized_attempt_at": _iso(latest.submitted_at or latest.started_at),
        "latest_total_earned_marks": rs.get("total_earned_marks"),
        "latest_maximum_marks": rs.get("maximum_marks"),
        "latest_marks_percent": rs.get("marks_percent"),
        "latest_total_questions": rs.get("total_questions"),
        "latest_attempted_questions": rs.get("attempted_questions"),
        "latest_attempt_rate_percent": rs.get("attempt_rate_percent"),
        "latest_objective_total": mcq_total,
        "latest_objective_attempted": mcq_attempted,
        "latest_objective_correct": mcq_correct,
        "latest_objective_wrong": mcq_wrong,
        "latest_blank_objective": blank_obj,
        "latest_objective_accuracy_percent": rs.get("objective_accuracy_percent"),
        "latest_negative_deducted": rs.get("negative_marks_deducted"),
        "latest_estimated_descriptive_marks": rs.get("estimated_descriptive_marks"),
        "latest_descriptive_max_marks": desc_max,
        "pending_descriptive_reviews": pending_desc_reviews,
        "pending_review_marks": rs.get("pending_review_marks"),
        "descriptive_is_estimated": bool(desc_max is not None and float(desc_max) > 0),
    }


def _build_pyq_context(user_id: int, subject_id: int, canon_topics: list[str]) -> dict[str, Any]:
    agg, analyzed_papers = aggregate_pyq_evidence(user_id, subject_id, canon_topics)
    has_unknown_marks = any(bool(v.get("has_unknown_marks")) for v in agg.values())

    has_optional_choices = False
    latest_pyq = (
        PyqAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
        .order_by(PyqAnalysis.created_at.desc(), PyqAnalysis.id.desc())
        .first()
    )
    if latest_pyq is not None:
        for q in PyqQuestion.query.filter_by(analysis_id=latest_pyq.id).all():
            txt = q.question_text or ""
            if _OR_ALTERNATIVE_RE.search(txt) and " or " in txt.lower():
                has_optional_choices = True
                break
            if not has_unknown_marks and q.marks is None:
                has_unknown_marks = True

    return {
        "analyzed_papers": analyzed_papers,
        "has_unknown_marks": has_unknown_marks,
        "has_optional_choices": has_optional_choices,
        "evidence_available": analyzed_papers > 0,
    }


def compute_subject_readiness(
    user_id: int,
    subject_id: int,
    *,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Compute deterministic, strictly read-only academic evidence for one owned subject.

    Returns None when the subject does not exist or is not owned by user_id.
    """
    subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()
    if subject is None:
        return None

    eval_now = _as_utc(now) or datetime.now(timezone.utc)

    syllabus_coverage, canon_topics, cov_map = _build_syllabus_coverage(user_id, subject.id)
    canon_set = set(canon_topics)

    profile_res = build_topic_learning_profiles(user_id, subject_id=subject.id)
    profiles = profile_res["profiles"]

    from app.services.adaptive_learning import _match_canonical_topic

    identity_stats = _analyze_question_identity_and_first_response(
        user_id=user_id,
        subject_id=subject.id,
        canon_topics=canon_topics,
        topic_lookup_fn=_match_canonical_topic,
    )
    by_topic_distinct = identity_stats["by_topic_distinct"]
    by_topic_distinct_ans = identity_stats["by_topic_distinct_answered"]
    by_topic_unverif = identity_stats["unverifiable_answered_by_topic"]
    by_topic_agg_pres = identity_stats["aggregate_only_presented_by_topic"]
    by_topic_fr = identity_stats["by_topic_first_response"]
    agg_pres_total = int(identity_stats["aggregate_only_presented_overall"])
    has_agg_only = bool(identity_stats["has_aggregate_only_attempts"])

    mistake_retry_count = (
        MistakeRetrySession.query.join(
            MistakeRecord, MistakeRetrySession.mistake_id == MistakeRecord.id
        )
        .filter(
            MistakeRetrySession.user_id == user_id,
            MistakeRecord.user_id == user_id,
            MistakeRecord.subject_id == subject.id,
            MistakeRetrySession.submitted_at.isnot(None),
        )
        .count()
    )

    quiz_q_total = 0
    quiz_c_total = 0
    quiz_inc_total = 0
    quiz_unanswered_total = 0
    adp_q_total = 0
    adp_c_total = 0

    strong_count = 0
    developing_count = 0
    weak_count = 0
    untested_count = 0
    stale_count = 0

    topics_with_exposure = 0
    assessed_syllabus_topics = 0
    sufficiently_assessed_topics = 0
    topics_with_unverifiable = 0

    topic_items: list[dict[str, Any]] = []
    for p in profiles:
        t_name = str(p["canonical_topic"])
        in_syllabus = t_name in canon_set

        q_tot = int(p["quiz_total"] or 0)
        q_cor = int(p["quiz_correct"] or 0)
        q_inc = int(p["quiz_incorrect"] or 0)
        q_skip = int(p["quiz_skipped"] or 0)
        a_tot = int(p["adaptive_independent_total"] or 0)
        a_cor = int(p["adaptive_independent_correct"] or 0)

        quiz_q_total += q_tot
        quiz_c_total += q_cor
        quiz_inc_total += q_inc
        quiz_unanswered_total += q_skip
        adp_q_total += a_tot
        adp_c_total += a_cor

        qualifying = q_tot + a_tot
        correct = q_cor + a_cor
        incorrect = q_inc + max(0, a_tot - a_cor)

        t_unverif = int(by_topic_unverif.get(t_name, 0))
        t_agg_pres = int(by_topic_agg_pres.get(t_name, 0))
        if t_agg_pres > 0:
            t_answered = None
            t_answered_acc = None
        else:
            t_answered = correct + incorrect
            t_answered_acc = round((correct / t_answered) * 100.0, 1) if t_answered > 0 else None

        accuracy = round((correct / qualifying) * 100.0, 1) if qualifying > 0 else None
        indep_q = p.get("independent_questions")
        mastery_status = classify_mastery_status(
            accuracy or 0.0,
            qualifying,
            distinct_questions=int(indep_q) if (qualifying > 0 and indep_q is not None) else None,
        )

        distinct_t = int(by_topic_distinct.get(t_name, 0))
        distinct_ans_t = int(by_topic_distinct_ans.get(t_name, 0))
        t_fr = by_topic_fr.get(t_name, {})
        t_fr_verified = int(t_fr.get("verified_first_response_count", 0))
        t_fr_correct = int(t_fr.get("first_response_correct_count", 0))
        t_fr_ambig = int(t_fr.get("first_response_ambiguous_count", 0))
        t_latest_ambig = int(t_fr.get("latest_response_ambiguous_count", 0))
        t_fr_acc = t_fr.get("first_response_accuracy_percent")
        t_distinct_latest_correct = int(t_fr.get("distinct_latest_correct_count", 0))
        t_ver_ans = int(t_fr.get("verified_answered_count", 0))
        t_ver_ans_acc = t_fr.get("verified_answered_accuracy_percent")
        rep_ans_t = max(0, t_ver_ans - distinct_ans_t)
        t_repeated_recovery_only = bool(
            distinct_ans_t >= MIN_QUESTIONS_FOR_STRONG
            and t_fr_acc is not None
            and t_fr_acc < 60.0
            and t_distinct_latest_correct > t_fr_correct
        )

        if (t_answered == 0 and t_agg_pres == 0) or (qualifying == 0):
            evidence_sufficiency = "none"
        elif (t_unverif > 0 or t_agg_pres > 0) and distinct_ans_t < MIN_QUESTIONS_FOR_STRONG:
            evidence_sufficiency = "unverifiable"
        elif distinct_ans_t >= MIN_QUESTIONS_FOR_STRONG:
            evidence_sufficiency = "sufficient"
        elif (t_answered or t_ver_ans) >= MIN_QUESTIONS_FOR_STRONG and distinct_ans_t < MIN_QUESTIONS_FOR_STRONG:
            evidence_sufficiency = "repeated_only"
        else:
            evidence_sufficiency = "limited"

        # Independent corroboration of shared mastery classification
        if mastery_status == "untested" or (t_answered is not None and t_answered == 0):
            corroborated: bool | None = None
        elif (t_agg_pres > 0 or t_unverif > 0) and distinct_ans_t < MIN_QUESTIONS_FOR_STRONG:
            corroborated = None
        elif mastery_status == "strong":
            if distinct_ans_t < MIN_QUESTIONS_FOR_STRONG or t_repeated_recovery_only or t_latest_ambig > 0:
                corroborated = False
            else:
                distinct_latest_acc = round((t_distinct_latest_correct / distinct_ans_t) * 100.0, 1)
                corroborated = classify_mastery_status(distinct_latest_acc, distinct_ans_t) == "strong"
        else:
            corroborated = (
                distinct_ans_t >= 1
                and t_unverif == 0
                and t_agg_pres == 0
                and evidence_sufficiency != "repeated_only"
            )

        last_practice_dt = None
        if p.get("last_independent_at"):
            last_practice_dt = _as_utc(datetime.fromisoformat(str(p["last_independent_at"])))
        days_since = max(0, (eval_now - last_practice_dt).days) if last_practice_dt is not None else None
        is_stale = bool(
            days_since is not None
            and days_since > STALE_DAYS_THRESHOLD
            and qualifying > 0
            and not p.get("has_recent_retention")
        )

        if mastery_status == "strong":
            strong_count += 1
        elif mastery_status == "developing":
            developing_count += 1
        elif mastery_status == "weak":
            weak_count += 1
        else:
            untested_count += 1

        if is_stale:
            stale_count += 1

        if in_syllabus:
            if qualifying >= 1:
                topics_with_exposure += 1
            if (t_answered is not None and t_answered >= 1) or (t_ver_ans >= 1) or (t_agg_pres >= 1):
                assessed_syllabus_topics += 1
                if distinct_ans_t >= MIN_QUESTIONS_FOR_STRONG:
                    sufficiently_assessed_topics += 1
            if t_unverif > 0 or t_agg_pres > 0:
                topics_with_unverifiable += 1

        topic_items.append(
            {
                "canonical_topic": t_name,
                "in_syllabus": in_syllabus,
                "mastery_status": mastery_status,
                "mastery_supported_by_distinct_evidence": corroborated,
                "repeated_recovery_only": t_repeated_recovery_only,
                "qualifying_questions": qualifying,
                "answered_count": t_answered,
                "verified_answered_count": t_ver_ans,
                "verified_answered_accuracy_percent": t_ver_ans_acc,
                "correct_count": correct,
                "incorrect_count": incorrect,
                "unanswered_count": q_skip if t_agg_pres == 0 else None,
                "aggregate_only_presented_count": t_agg_pres,
                "accuracy_percent": accuracy,
                "answered_accuracy_percent": t_answered_acc,
                "distinct_question_count": distinct_t,
                "distinct_answered_question_count": distinct_ans_t,
                "repeated_answered_exposure_count": rep_ans_t,
                "unverifiable_answered_count": t_unverif,
                "first_response_correct_count": t_fr_correct,
                "verified_first_response_count": t_fr_verified,
                "first_response_ambiguous_count": t_fr_ambig,
                "latest_response_ambiguous_count": t_latest_ambig,
                "first_response_accuracy_percent": t_fr_acc,
                "evidence_sufficiency": evidence_sufficiency,
                "coverage_score": cov_map.get(t_name, p.get("syllabus_coverage")),
                "unresolved_mistakes": int(p["unresolved_mistakes"] or 0),
                "due_cards": int(p["revision_cards_due"] or 0),
                "last_practice_at": _iso(last_practice_dt),
                "stale_evidence": is_stale,
            }
        )

    qualifying_total = quiz_q_total + adp_q_total
    correct_total = quiz_c_total + adp_c_total
    incorrect_total = quiz_inc_total + max(0, adp_q_total - adp_c_total)
    practice_acc = round((correct_total / qualifying_total) * 100.0, 1) if qualifying_total > 0 else None

    ov_fr = identity_stats["overall_first_response"]
    ver_ans_total = int(ov_fr["verified_answered_count"])
    ver_ans_acc = ov_fr["verified_answered_accuracy_percent"]

    if has_agg_only:
        answered_total = None
        answered_acc = None
        unanswered_out = None
    else:
        answered_total = correct_total + incorrect_total
        answered_acc = round((correct_total / answered_total) * 100.0, 1) if answered_total > 0 else None
        unanswered_out = quiz_unanswered_total

    distinct_total = int(identity_stats["overall_distinct_count"])
    distinct_ans_total = int(identity_stats["overall_distinct_answered_count"])
    unverif_total = int(identity_stats["unverifiable_answered_overall"])
    rep_ans_total = max(0, ver_ans_total - distinct_ans_total)
    fr_verified = int(ov_fr["verified_first_response_count"])
    fr_correct = int(ov_fr["first_response_correct_count"])
    fr_ambig = int(ov_fr["first_response_ambiguous_count"])
    fr_acc = ov_fr["first_response_accuracy_percent"]
    fr_cov = (
        round((fr_verified / distinct_ans_total) * 100.0, 1)
        if distinct_ans_total > 0
        else None
    )

    if qualifying_total == 0:
        ind_status = "not_applicable"
    elif unverif_total > 0 and distinct_ans_total == 0:
        ind_status = "unverifiable"
    elif unverif_total > 0:
        ind_status = "partially_verified"
    elif rep_ans_total is not None and rep_ans_total > 0:
        ind_status = "repeated_exposures_detected"
    else:
        ind_status = "verified_distinct"

    total_syl = len(canon_topics)
    if total_syl > 0:
        unassessed_syl = total_syl - assessed_syllabus_topics
        limited_syl = assessed_syllabus_topics - sufficiently_assessed_topics
        assessed_pct = round((assessed_syllabus_topics / total_syl) * 100.0, 1)
        sufficient_pct = round((sufficiently_assessed_topics / total_syl) * 100.0, 1)
    else:
        unassessed_syl = 0
        limited_syl = 0
        assessed_pct = None
        sufficient_pct = None

    mistakes_summary = _build_mistakes_summary(user_id, subject.id)
    revision_summary = _build_revision_summary(user_id, subject.id, eval_now)
    mock_exams_summary = _build_mock_exams_summary(user_id, subject.id, eval_now)
    pyq_context = _build_pyq_context(user_id, subject.id, canon_topics)

    evidence_availability = {
        "has_syllabus_analysis": syllabus_coverage["analyzed"],
        "has_practice_evidence": qualifying_total > 0,
        "has_answered_practice_evidence": bool(answered_total and answered_total > 0),
        "has_independent_practice_evidence": distinct_ans_total > 0,
        "has_finalized_mock_evidence": mock_exams_summary["finalized_attempts"] > 0,
        "has_revision_evidence": revision_summary["total_cards"] > 0,
        "has_mistake_records": mistakes_summary["total"] > 0,
        "has_pyq_evidence": pyq_context["evidence_available"],
        "has_reliable_topic_denominator": total_syl > 0,
    }

    limitations: list[dict[str, str]] = []
    if not syllabus_coverage["analyzed"]:
        limitations.append(
            {
                "code": "no_syllabus_analysis",
                "message": "No syllabus analysis exists for this subject; syllabus coverage and assessment breadth cannot be calculated.",
            }
        )
    if has_agg_only:
        limitations.append(
            {
                "code": "aggregate_only_quiz_history",
                "message": "Some historical quiz attempts lack individual QuizResponse rows; answered-only accuracy and exact blank counts are unavailable.",
            }
        )
    if 0 < distinct_ans_total < MIN_QUESTIONS_FOR_STRONG and (answered_total or 0) > 0:
        limitations.append(
            {
                "code": "insufficient_independent_samples",
                "message": f"Only {distinct_ans_total} distinct answered question(s) recorded; at least {MIN_QUESTIONS_FOR_STRONG} distinct questions per topic are required for independent Strong corroboration.",
            }
        )
    if total_syl > 0 and assessed_syllabus_topics < total_syl:
        limitations.append(
            {
                "code": "incomplete_topic_assessment",
                "message": f"{total_syl - assessed_syllabus_topics} of {total_syl} syllabus topic(s) remain unassessed with answered evidence.",
            }
        )
    if rep_ans_total is not None and rep_ans_total > 0:
        limitations.append(
            {
                "code": "repeated_quiz_exposure",
                "message": f"{rep_ans_total} repeated answered exposure(s) detected across practice attempts; repeated exposures do not add independent depth.",
            }
        )
    if unverif_total > 0:
        limitations.append(
            {
                "code": "question_independence_unverified",
                "message": f"{unverif_total} answered response(s) lack verifiable question payloads and are excluded from verified distinct counts.",
            }
        )
    if fr_ambig > 0:
        limitations.append(
            {
                "code": "ambiguous_first_response_chronology",
                "message": f"{fr_ambig} distinct question(s) had equally timed conflicting first responses and were excluded from verified first-response accuracy.",
            }
        )
    if any(t.get("repeated_recovery_only") for t in topic_items):
        limitations.append(
            {
                "code": "repeated_question_recovery_without_transfer",
                "message": "Improvement on one or more topics occurred by repeating previously missed questions rather than solving new distinct questions.",
            }
        )
    if mock_exams_summary["finalized_attempts"] == 0:
        limitations.append(
            {
                "code": "no_finalized_mock_exams",
                "message": "No finalized mock examination attempts exist for this subject.",
            }
        )
    if mock_exams_summary["pending_descriptive_reviews"] > 0:
        limitations.append(
            {
                "code": "pending_descriptive_review",
                "message": "One or more descriptive mock responses lack reference evidence and remain pending self-review.",
            }
        )
    if mock_exams_summary["descriptive_is_estimated"]:
        limitations.append(
            {
                "code": "descriptive_grades_are_estimates",
                "message": "Offline descriptive mock exam marks are heuristic estimates and separate from confirmed objective accuracy.",
            }
        )
    if pyq_context["has_unknown_marks"]:
        limitations.append(
            {
                "code": "unknown_pyq_marks",
                "message": "Some PYQ questions do not specify marks and are preserved as unknown.",
            }
        )
    if mistakes_summary["total"] > 0 or mock_exams_summary["finalized_attempts"] > 0:
        limitations.append(
            {
                "code": "mock_mistake_origin_unavailable",
                "message": "Persisted MistakeOccurrence records do not store a separate mock_exam_attempt_id foreign key.",
            }
        )
    limitations.append(
        {
            "code": "unavailable_exam_date",
            "message": "Subject records do not store an exam_date field; exam dates reside on StudyPlan records.",
        }
    )

    payload = {
        "subject": {
            "id": subject.id,
            "name": subject.name,
            "subject_code": subject.subject_code,
            "semester": subject.semester,
        },
        "syllabus_coverage": syllabus_coverage,
        "assessment_breadth": {
            "total_syllabus_topics": total_syl,
            "topics_with_exposure": topics_with_exposure,
            "assessed_syllabus_topics": assessed_syllabus_topics,
            "unassessed_syllabus_topics": unassessed_syl,
            "sufficiently_assessed_topics": sufficiently_assessed_topics,
            "limited_evidence_topics": limited_syl,
            "topics_with_unverifiable_evidence": topics_with_unverifiable,
            "assessed_percent": assessed_pct,
            "sufficiently_assessed_percent": sufficient_pct,
        },
        "practice_evidence": {
            "quiz_question_count": quiz_q_total,
            "quiz_correct_count": quiz_c_total,
            "quiz_incorrect_count": quiz_inc_total,
            "adaptive_independent_count": adp_q_total,
            "adaptive_independent_correct_count": adp_c_total,
            "excluded_identical_retries": identity_stats["excluded_identical_retries"],
            "mistake_retry_count": mistake_retry_count,
            "qualifying_questions": qualifying_total,
            "answered_count": answered_total,
            "verified_answered_count": ver_ans_total,
            "verified_answered_accuracy_percent": ver_ans_acc,
            "aggregate_only_presented_count": agg_pres_total,
            "correct_count": correct_total,
            "incorrect_count": incorrect_total,
            "unanswered_count": unanswered_out,
            "accuracy_percent": practice_acc,
            "answered_accuracy_percent": answered_acc,
            "distinct_question_count": distinct_total,
            "distinct_answered_question_count": distinct_ans_total,
            "repeated_answered_exposure_count": rep_ans_total,
            "unverifiable_answered_count": unverif_total,
            "first_response_correct_count": fr_correct,
            "verified_first_response_count": fr_verified,
            "first_response_ambiguous_count": fr_ambig,
            "latest_response_ambiguous_count": int(ov_fr["latest_response_ambiguous_count"]),
            "first_response_accuracy_percent": fr_acc,
            "first_response_coverage_percent": fr_cov,
            "independence_verification_status": ind_status,
            "denominator_policy": "qualifying_questions_includes_unanswered_quiz_responses",
        },
        "topic_mastery": {
            "strong": strong_count,
            "developing": developing_count,
            "weak": weak_count,
            "untested": untested_count,
            "stale_topics_count": stale_count,
            "topics": topic_items,
        },
        "mistakes_summary": mistakes_summary,
        "revision_summary": revision_summary,
        "mock_exams_summary": mock_exams_summary,
        "pyq_context": pyq_context,
        "evidence_availability": evidence_availability,
        "data_limitations": limitations,
    }

    has_question_supply = any(
        int(p.get("available_bank_questions") or 0) > 0 or int(p.get("available_evidence_pages") or 0) > 0
        for p in profiles
    )
    if not has_question_supply:
        has_question_supply = (
            QuizQuestionBank.query.filter_by(user_id=user_id, subject_id=subject.id).first() is not None
            or StudyDocument.query.filter(
                StudyDocument.user_id == user_id,
                StudyDocument.subject_id == subject.id,
                StudyDocument.extraction_status == "completed",
                StudyDocument.category != "syllabus",
            ).first()
            is not None
        )

    prep_summary = build_preparation_summary(payload)
    trends = compute_learning_trends(identity_stats["comparable_batches"])
    insights = generate_learning_insights(payload, prep_summary, trends)
    rec_action = select_recommended_action(payload, has_question_supply=has_question_supply)

    payload["preparation_summary"] = prep_summary
    payload["learning_trends"] = trends
    payload["learning_insights"] = insights
    payload["recommended_action"] = rec_action
    return payload
