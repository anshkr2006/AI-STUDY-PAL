"""Deterministic, Offline Personalized Learning Insights Engine (Phase 8F.2).

Consumes already-aggregated Phase 8F.1/8F.1A readiness evidence (zero extra DB queries,
zero DB writes, zero external AI calls).

Trend thresholds are transparent product heuristics, not calibrated scientific predictions.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

TREND_MIN_BATCH_ANSWERED = 2
TREND_MIN_DELTA_PERCENT = 15.0
MAX_PRIMARY_INSIGHTS = 5


def _plural(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n} {singular if n == 1 else (plural or singular + 's')}"


def _safe_route(base_path: str, *, subject_id: int | None = None, topic: str | None = None) -> str:
    params: dict[str, Any] = {}
    if subject_id is not None:
        params["subject_id"] = int(subject_id)
    if topic:
        params["topic"] = str(topic)
    if not params:
        return base_path
    return f"{base_path}?{urlencode(params)}"


def compute_learning_trends(comparable_batches: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute conservative trends from non-overlapping same-topic, same-difficulty quiz batches."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for b in comparable_batches:
        if int(b.get("answered_count") or 0) < TREND_MIN_BATCH_ANSWERED:
            continue
        if b.get("submitted_at") is None:
            continue
        key = (str(b["canonical_topic"]), str(b.get("difficulty") or "medium").lower())
        grouped.setdefault(key, []).append(b)

    topic_trends: list[dict[str, Any]] = []
    statuses_seen: set[str] = set()

    for (topic, diff), batches in sorted(grouped.items()):
        batches_sorted = sorted(batches, key=lambda x: str(x["submitted_at"]))
        if len(batches_sorted) < 2:
            continue

        # Non-overlapping split: earlier half vs recent half
        mid = len(batches_sorted) // 2
        earlier = batches_sorted[:mid]
        recent = batches_sorted[mid:]

        e_ans = sum(int(x["answered_count"]) for x in earlier)
        e_cor = sum(int(x["correct_count"]) for x in earlier)
        r_ans = sum(int(x["answered_count"]) for x in recent)
        r_cor = sum(int(x["correct_count"]) for x in recent)

        if e_ans < TREND_MIN_BATCH_ANSWERED or r_ans < TREND_MIN_BATCH_ANSWERED:
            continue

        e_pct = round((e_cor / e_ans) * 100.0, 1)
        r_pct = round((r_cor / r_ans) * 100.0, 1)
        delta = round(r_pct - e_pct, 1)

        if delta >= TREND_MIN_DELTA_PERCENT:
            status = "improving"
        elif delta <= -TREND_MIN_DELTA_PERCENT:
            status = "declining"
        else:
            status = "stable"

        statuses_seen.add(status)
        topic_trends.append(
            {
                "canonical_topic": topic,
                "difficulty": diff,
                "status": status,
                "earlier_correct": e_cor,
                "earlier_total": e_ans,
                "earlier_percent": e_pct,
                "recent_correct": r_cor,
                "recent_total": r_ans,
                "recent_percent": r_pct,
                "delta_percent": delta,
                "date_range": {
                    "start": str(earlier[0]["submitted_at"]),
                    "end": str(recent[-1]["submitted_at"]),
                },
                "comparison_scope": "same_topic_same_difficulty_quiz_batches",
            }
        )

    if not topic_trends:
        overall = "insufficient_data"
    elif statuses_seen == {"improving"}:
        overall = "improving"
    elif statuses_seen == {"declining"}:
        overall = "declining"
    elif "improving" in statuses_seen and "declining" in statuses_seen:
        overall = "insufficient_data"
    elif "improving" in statuses_seen:
        overall = "improving"
    elif "declining" in statuses_seen:
        overall = "declining"
    else:
        overall = "stable"

    return {
        "overall_status": overall,
        "topic_trends": topic_trends,
        "heuristic_note": (
            f"Product heuristic comparing non-overlapping same-topic, same-difficulty quiz batches "
            f"(>= {TREND_MIN_BATCH_ANSWERED} answered questions per window, +/-{TREND_MIN_DELTA_PERCENT}% threshold). "
            f"Not a calibrated learning prediction."
        ),
    }


def build_preparation_summary(readiness: dict[str, Any]) -> dict[str, Any]:
    """Build descriptive, non-predictive preparation summary from readiness evidence."""
    syl = readiness["syllabus_coverage"]
    breadth = readiness["assessment_breadth"]
    mastery = readiness["topic_mastery"]
    mistakes = readiness["mistakes_summary"]
    revision = readiness["revision_summary"]
    mock = readiness["mock_exams_summary"]
    topics = mastery["topics"]

    corroborated_strong = sum(
        1
        for t in topics
        if t["mastery_status"] == "strong" and t["mastery_supported_by_distinct_evidence"] is True
    )
    topics_attention = sum(
        1
        for t in topics
        if t["mastery_status"] == "weak" or int(t["unresolved_mistakes"] or 0) > 0
    )
    repeated_concern = sum(
        1
        for t in topics
        if int(t.get("repeated_answered_exposure_count") or 0) > 0 or t.get("repeated_recovery_only")
    )

    return {
        "total_syllabus_topics": breadth["total_syllabus_topics"],
        "meaningfully_assessed_topics": breadth["assessed_syllabus_topics"],
        "sufficiently_assessed_topics": breadth["sufficiently_assessed_topics"],
        "unassessed_topics": breadth["unassessed_syllabus_topics"],
        "limited_evidence_topics": breadth["limited_evidence_topics"],
        "corroborated_strong_topics": corroborated_strong,
        "topics_requiring_attention": topics_attention,
        "stale_evidence_topics": mastery["stale_topics_count"],
        "repeated_exposure_concern_topics": repeated_concern,
        "unresolved_mistakes": mistakes["unresolved"],
        "improving_mistakes": mistakes["improving"],
        "overdue_revision_cards": revision["overdue_cards"],
        "has_finalized_mock_evidence": mock["finalized_attempts"] > 0,
        "syllabus_analyzed": syl["analyzed"],
        "syllabus_coverage_percent": syl["overall_percent"],
    }


def generate_learning_insights(
    readiness: dict[str, Any],
    prep_summary: dict[str, Any],
    trends: dict[str, Any],
) -> list[dict[str, Any]]:
    """Generate up to 5 prioritized, non-redundant, grounded insights."""
    syl = readiness["syllabus_coverage"]
    breadth = readiness["assessment_breadth"]
    pe = readiness["practice_evidence"]
    mastery = readiness["topic_mastery"]
    mistakes = readiness["mistakes_summary"]
    revision = readiness["revision_summary"]
    mock = readiness["mock_exams_summary"]
    avail = readiness["evidence_availability"]
    topics = mastery["topics"]

    insights: list[dict[str, Any]] = []

    def add(
        insight_id: str,
        category: str,
        severity: str,
        title: str,
        message: str,
        *,
        topic: str | None = None,
        evidence: dict[str, Any] | None = None,
    ) -> None:
        insights.append(
            {
                "id": insight_id,
                "category": category,
                "severity": severity,
                "title": title,
                "message": message,
                "topic": topic,
                "evidence": evidence or {},
            }
        )

    # Mock exam gap: strong practice quizzes but low mock exam performance
    mock_pct = mock.get("latest_marks_percent")
    prac_acc = pe.get("accuracy_percent")
    if (
        mock.get("finalized_attempts", 0) > 0
        and mock_pct is not None
        and float(mock_pct) < 50.0
        and prac_acc is not None
        and float(prac_acc) >= 75.0
    ):
        add(
            "mock_exam_gap",
            "mock_exam",
            "warning",
            "Mock exam performance trails practice quizzes",
            f"Practice accuracy is {prac_acc}%, but the latest mock exam scored {mock_pct}%. Focus on timed exam practice and weak mock topics.",
            evidence={"practice_accuracy_percent": prac_acc, "latest_mock_marks_percent": mock_pct},
        )

    # 1. No academic activity at all
    if (
        not avail["has_syllabus_analysis"]
        and not avail["has_practice_evidence"]
        and not avail["has_finalized_mock_evidence"]
        and not avail["has_revision_evidence"]
    ):
        add(
            "no_academic_activity",
            "onboarding",
            "info",
            "No academic evidence recorded yet",
            "Upload your syllabus or study notes and complete a short practice quiz to establish baseline evidence.",
        )
        return insights

    # 2. Missing syllabus analysis
    if not syl["analyzed"]:
        add(
            "missing_syllabus_analysis",
            "syllabus",
            "info",
            "Syllabus analysis not completed",
            "Run Syllabus Analyzer to track topic coverage and assessment breadth against your official course topics.",
        )

    # 22. Blank-only practice activity
    if pe["qualifying_questions"] > 0 and pe["answered_count"] == 0 and pe["unanswered_count"]:
        add(
            "blank_only_practice",
            "practice",
            "attention",
            "Practice attempts contain only unanswered questions",
            f"All {_plural(pe['unanswered_count'], 'question')} in submitted quizzes were left blank, so answered accuracy cannot be established.",
            evidence={"unanswered_count": pe["unanswered_count"]},
        )

    # 2 & 3. Notes available / strong coverage with no or limited assessment
    if syl["analyzed"] and pe["qualifying_questions"] == 0 and mock["finalized_attempts"] == 0:
        add(
            "notes_without_practice",
            "assessment",
            "attention",
            "Syllabus reviewed, but no answered practice yet",
            f"Notes cover {syl['overall_percent']}% across {_plural(syl['total_topics'], 'topic')}, but zero practice questions have been answered.",
            evidence={"coverage_percent": syl["overall_percent"], "total_topics": syl["total_topics"]},
        )
    elif (
        syl["analyzed"]
        and syl["overall_percent"] is not None
        and syl["overall_percent"] >= 70.0
        and breadth["total_syllabus_topics"] > 0
        and breadth["assessed_syllabus_topics"] < max(1, breadth["total_syllabus_topics"] // 2)
    ):
        add(
            "limited_assessment_breadth",
            "assessment",
            "attention",
            "Most syllabus topics still need assessment",
            f"Notes cover {syl['overall_percent']}% of your syllabus, but only {breadth['assessed_syllabus_topics']} of {_plural(breadth['total_syllabus_topics'], 'topic')} have answered practice evidence ({breadth['assessed_percent']}%).",
            evidence={
                "assessed_topics": breadth["assessed_syllabus_topics"],
                "total_topics": breadth["total_syllabus_topics"],
                "assessed_percent": breadth["assessed_percent"],
            },
        )
    elif breadth["unassessed_syllabus_topics"] > 0 and breadth["assessed_syllabus_topics"] > 0:
        n_un = breadth["unassessed_syllabus_topics"]
        verb = "has" if n_un == 1 else "have"
        add(
            "unassessed_syllabus_topics",
            "assessment",
            "info",
            "Unassessed syllabus topics remain",
            f"{_plural(n_un, 'syllabus topic')} still {verb} no answered practice evidence.",
            evidence={"unassessed_topics": n_un},
        )

    # 10 & 11. Mistakes
    if mistakes["unresolved"] > 0:
        rep_note = f" ({mistakes['repeated']} repeated)" if mistakes["repeated"] > 0 else ""
        add(
            "unresolved_mistakes",
            "mistakes",
            "attention",
            "Unresolved mistakes need targeted review",
            f"You have {_plural(mistakes['unresolved'], 'unresolved mistake')}{rep_note} in your Mistake Notebook.",
            evidence={"unresolved": mistakes["unresolved"], "repeated": mistakes["repeated"]},
        )
    elif mistakes["improving"] > 0:
        add(
            "improving_mistakes",
            "mistakes",
            "positive",
            "Mistakes are improving through retries",
            f"{_plural(mistakes['improving'], 'mistake')} reached Improving status; one more consecutive correct retry resolves them.",
            evidence={"improving": mistakes["improving"]},
        )

    # 12. Overdue revision cards
    if revision["overdue_cards"] > 0:
        add(
            "overdue_revision_cards",
            "revision",
            "attention",
            "Overdue flashcards need recall review",
            f"{_plural(revision['overdue_cards'], 'flashcard')} are overdue for spaced repetition review.",
            evidence={"overdue_cards": revision["overdue_cards"], "due_cards": revision["due_cards"]},
        )

    # 6 & 7 & 24. Repeated exposure / uncorroborated strong / repeated recovery without transfer
    uncorrob_strong = [
        t for t in topics if t["mastery_status"] == "strong" and t["mastery_supported_by_distinct_evidence"] is False
    ]
    recovery_only_topics = [t for t in topics if t.get("repeated_recovery_only")]
    if recovery_only_topics:
        t0 = recovery_only_topics[0]
        add(
            "repeated_recovery_without_transfer",
            "independence",
            "attention",
            "Improvement relies on repeated questions",
            f"In {t0['canonical_topic']}, accuracy improved by repeating previously missed questions (first-response {t0['first_response_accuracy_percent']}%). Try new distinct questions to verify transfer.",
            topic=t0["canonical_topic"],
            evidence={
                "first_response_accuracy_percent": t0["first_response_accuracy_percent"],
                "distinct_answered": t0["distinct_answered_question_count"],
            },
        )
    elif uncorrob_strong:
        t0 = uncorrob_strong[0]
        add(
            "uncorroborated_strong_mastery",
            "independence",
            "attention",
            "Strong historical score lacks independent breadth",
            f"{t0['canonical_topic']} shows {t0['accuracy_percent']}% historical accuracy, but only {_plural(t0['distinct_answered_question_count'], 'distinct answered question')} or low first-response accuracy ({t0['first_response_accuracy_percent']}%).",
            topic=t0["canonical_topic"],
            evidence={
                "accuracy_percent": t0["accuracy_percent"],
                "distinct_answered": t0["distinct_answered_question_count"],
                "first_response_accuracy_percent": t0["first_response_accuracy_percent"],
            },
        )
    elif pe["repeated_answered_exposure_count"] is not None and pe["repeated_answered_exposure_count"] > 0:
        add(
            "repeated_question_exposure",
            "independence",
            "info",
            "Repeated question exposures detected",
            f"{_plural(pe['repeated_answered_exposure_count'], 'answered response')} repeated previously seen questions; distinct answered questions stand at {pe['distinct_answered_question_count']}.",
            evidence={
                "repeated_exposures": pe["repeated_answered_exposure_count"],
                "distinct_answered": pe["distinct_answered_question_count"],
            },
        )

    # 9. Weak observed performance (sample-size qualified)
    weak_topics = [t for t in topics if t["mastery_status"] == "weak"]
    if weak_topics:
        wt = weak_topics[0]
        add(
            "weak_topic_observed",
            "mastery",
            "attention",
            f"Weak performance observed in {wt['canonical_topic']}",
            f"Accuracy is {wt['accuracy_percent']}% across {_plural(wt['qualifying_questions'], 'qualifying question')} ({_plural(wt['distinct_answered_question_count'], 'distinct answered question')}).",
            topic=wt["canonical_topic"],
            evidence={
                "accuracy_percent": wt["accuracy_percent"],
                "qualifying_questions": wt["qualifying_questions"],
                "distinct_answered": wt["distinct_answered_question_count"],
            },
        )

    # 13. Strong but stale
    stale_strong = [t for t in topics if t["mastery_status"] == "strong" and t["stale_evidence"]]
    if stale_strong:
        st = stale_strong[0]
        add(
            "stale_strong_evidence",
            "retention",
            "info",
            f"{st['canonical_topic']} needs a retention refresh",
            f"{st['canonical_topic']} has Strong historical performance ({st['accuracy_percent']}%), but has not been practised in over 14 days.",
            topic=st["canonical_topic"],
        )

    # 17, 18, 19. Mock exam results, pending descriptive review, and practice vs mock gap
    if mock["finalized_attempts"] > 0:
        if mock["pending_descriptive_reviews"] > 0:
            add(
                "pending_descriptive_review",
                "mock_exam",
                "info",
                "Descriptive mock answers awaiting self-review",
                f"{_plural(mock['pending_descriptive_reviews'], 'descriptive response')} lacked reference evidence and remain pending review.",
                evidence={"pending_reviews": mock["pending_descriptive_reviews"]},
            )
        elif (
            pe["answered_accuracy_percent"] is not None
            and mock["latest_objective_accuracy_percent"] is not None
            and abs(pe["answered_accuracy_percent"] - mock["latest_objective_accuracy_percent"]) >= 25.0
        ):
            add(
                "practice_mock_gap",
                "mock_exam",
                "attention",
                "Mock exam accuracy differs from topic practice",
                f"Topic practice answered accuracy is {pe['answered_accuracy_percent']}%, compared to {mock['latest_objective_accuracy_percent']}% objective accuracy in your latest mock exam.",
                evidence={
                    "practice_answered_accuracy": pe["answered_accuracy_percent"],
                    "mock_objective_accuracy": mock["latest_objective_accuracy_percent"],
                },
            )
        else:
            add(
                "mock_exam_available",
                "mock_exam",
                "info",
                "Latest finalized mock exam recorded",
                f"Scored {mock['latest_total_earned_marks']}/{mock['latest_maximum_marks']} ({mock['latest_marks_percent']}%) with {mock['latest_attempted_questions']}/{mock['latest_total_questions']} questions attempted.",
                evidence={"marks_percent": mock["latest_marks_percent"]},
            )

    # 14 & 15. Verified learning trends
    improving_t = [tr for tr in trends["topic_trends"] if tr["status"] == "improving"]
    declining_t = [tr for tr in trends["topic_trends"] if tr["status"] == "declining"]
    if declining_t:
        tr = declining_t[0]
        add(
            "verified_performance_decline",
            "trend",
            "attention",
            f"Recent decline in {tr['canonical_topic']}",
            f"Comparable {tr['difficulty']} quiz batches moved from {tr['earlier_percent']}% to {tr['recent_percent']}%.",
            topic=tr["canonical_topic"],
            evidence=tr,
        )
    elif improving_t:
        tr = improving_t[0]
        add(
            "verified_learning_improvement",
            "trend",
            "positive",
            f"Observed improvement in {tr['canonical_topic']}",
            f"Comparable {tr['difficulty']} quiz batches moved from {tr['earlier_percent']}% to {tr['recent_percent']}%.",
            topic=tr["canonical_topic"],
            evidence=tr,
        )

    # 8. Supported Strong performance
    if prep_summary["corroborated_strong_topics"] > 0 and not uncorrob_strong:
        add(
            "supported_strong_performance",
            "mastery",
            "positive",
            "Corroborated Strong mastery demonstrated",
            f"{_plural(prep_summary['corroborated_strong_topics'], 'topic')} achieved >=80% accuracy backed by at least 3 distinct answered questions.",
            evidence={"corroborated_strong_topics": prep_summary["corroborated_strong_topics"]},
        )

    # 21. Incomplete or unverifiable historical evidence
    if pe["unverifiable_answered_count"] > 0 or pe["aggregate_only_presented_count"] > 0:
        add(
            "unverifiable_historical_evidence",
            "data_quality",
            "info",
            "Some historical records lack question-level identity",
            "Older aggregate-only or incomplete quiz records cannot be verified for question independence and are tracked separately.",
        )

    # 5. Limited distinct-question evidence
    if (
        0 < pe["distinct_answered_question_count"] < 3
        and not recovery_only_topics
        and not uncorrob_strong
    ):
        add(
            "limited_distinct_evidence",
            "independence",
            "info",
            "Small independent question sample",
            f"Only {_plural(pe['distinct_answered_question_count'], 'distinct question')} have been answered so far; answer at least 3 distinct questions per topic for Strong mastery.",
            evidence={"distinct_answered": pe["distinct_answered_question_count"]},
        )

    # Prioritize attention > positive > info, preserve deterministic order, cap at 5
    priority_rank = {"attention": 0, "positive": 1, "info": 2}
    insights.sort(key=lambda item: priority_rank.get(item["severity"], 9))
    return insights[:MAX_PRIMARY_INSIGHTS]


def select_recommended_action(
    readiness: dict[str, Any],
    *,
    has_question_supply: bool,
) -> dict[str, Any] | None:
    """Select one deterministic, safe, non-mutating recommended next action."""
    subject = readiness["subject"]
    sid = int(subject["id"])
    syl = readiness["syllabus_coverage"]
    mistakes = readiness["mistakes_summary"]
    revision = readiness["revision_summary"]
    mock = readiness["mock_exams_summary"]
    topics = readiness["topic_mastery"]["topics"]

    if not syl["analyzed"] and not readiness["evidence_availability"]["has_practice_evidence"]:
        if not has_question_supply:
            return {
                "type": "upload_materials",
                "label": "Upload study materials",
                "reason": "Add lecture notes or your syllabus PDF so quizzes and coverage analysis can run.",
                "subject_id": sid,
                "topic": None,
                "route": _safe_route("/dashboard/materials", subject_id=sid),
                "evidence": {},
            }
        return {
            "type": "analyze_syllabus",
            "label": "Analyze course syllabus",
            "reason": "Extract canonical syllabus topics to track coverage and unassessed gaps.",
            "subject_id": sid,
            "topic": None,
            "route": "/dashboard/syllabus",
            "evidence": {},
        }

    if mistakes["unresolved"] > 0:
        topic_row = next((t for t in topics if int(t["unresolved_mistakes"] or 0) > 0), None)
        target_topic = topic_row["canonical_topic"] if topic_row else None
        topic_unresolved = int(topic_row["unresolved_mistakes"] or 0) if topic_row else 0
        if target_topic and topic_unresolved > 0:
            if mistakes["unresolved"] > topic_unresolved:
                reason = (
                    f"You have {_plural(topic_unresolved, 'unresolved mistake')} in this topic "
                    f"({mistakes['unresolved']} across this subject)."
                )
            else:
                reason = f"You have {_plural(topic_unresolved, 'unresolved mistake')} in this topic."
        else:
            reason = f"{_plural(mistakes['unresolved'], 'unresolved mistake')} await retry practice."
        return {
            "type": "review_mistakes",
            "label": f"Review {target_topic} mistakes" if target_topic else "Review unresolved mistakes",
            "reason": reason,
            "subject_id": sid,
            "topic": target_topic,
            "route": _safe_route("/dashboard/mistakes", subject_id=sid, topic=target_topic),
            "evidence": {
                "topic_unresolved": topic_unresolved,
                "subject_unresolved": mistakes["unresolved"],
            },
        }

    if revision["overdue_cards"] > 0:
        target_topic = next((t["canonical_topic"] for t in topics if int(t["due_cards"] or 0) > 0), None)
        return {
            "type": "complete_revision",
            "label": "Complete overdue flashcards",
            "reason": f"{_plural(revision['overdue_cards'], 'overdue flashcard')} are ready for spaced repetition.",
            "subject_id": sid,
            "topic": target_topic,
            "route": _safe_route("/dashboard/revision", subject_id=sid, topic=target_topic),
            "evidence": {"overdue_cards": revision["overdue_cards"]},
        }

    weak_topics = [t for t in topics if t["mastery_status"] == "weak"]
    if weak_topics:
        wt = weak_topics[0]
        return {
            "type": "practise_weak_topic",
            "label": f"Practise {wt['canonical_topic']}",
            "reason": f"Current accuracy is {wt['accuracy_percent']}% across {_plural(wt['qualifying_questions'], 'question')}.",
            "subject_id": sid,
            "topic": wt["canonical_topic"],
            "route": _safe_route("/dashboard/adaptive", subject_id=sid, topic=wt["canonical_topic"]),
            "evidence": {"accuracy_percent": wt["accuracy_percent"]},
        }

    uncorrob_or_recovery = [
        t for t in topics if t.get("repeated_recovery_only") or (t["mastery_status"] == "strong" and t["mastery_supported_by_distinct_evidence"] is False)
    ]
    if uncorrob_or_recovery and has_question_supply:
        ut = uncorrob_or_recovery[0]
        return {
            "type": "attempt_independent_questions",
            "label": f"Try new {ut['canonical_topic']} questions",
            "reason": f"Verify independent transfer on {ut['canonical_topic']} beyond repeated questions.",
            "subject_id": sid,
            "topic": ut["canonical_topic"],
            "route": _safe_route("/dashboard/adaptive", subject_id=sid, topic=ut["canonical_topic"]),
            "evidence": {"distinct_answered": ut["distinct_answered_question_count"]},
        }

    untested = [t for t in topics if t["mastery_status"] == "untested"]
    if untested and has_question_supply:
        ut = untested[0]
        return {
            "type": "assess_untested_topic",
            "label": f"Assess {ut['canonical_topic']}",
            "reason": "This syllabus topic has no answered practice evidence yet.",
            "subject_id": sid,
            "topic": ut["canonical_topic"],
            "route": _safe_route("/dashboard/adaptive", subject_id=sid, topic=ut["canonical_topic"]),
            "evidence": {},
        }

    stale_topics = [t for t in topics if t["stale_evidence"]]
    if stale_topics and has_question_supply:
        st = stale_topics[0]
        return {
            "type": "refresh_stale_learning",
            "label": f"Refresh {st['canonical_topic']}",
            "reason": "No independent practice recorded in the last 14 days.",
            "subject_id": sid,
            "topic": st["canonical_topic"],
            "route": _safe_route("/dashboard/adaptive", subject_id=sid, topic=st["canonical_topic"]),
            "evidence": {},
        }

    if mock["pending_descriptive_reviews"] > 0:
        return {
            "type": "review_mock_result",
            "label": "Review mock exam results",
            "reason": f"{_plural(mock['pending_descriptive_reviews'], 'descriptive answer')} are pending self-review.",
            "subject_id": sid,
            "topic": None,
            "route": _safe_route("/dashboard/mock-exams", subject_id=sid),
            "evidence": {"pending_descriptive_reviews": mock["pending_descriptive_reviews"]},
        }

    if mock["finalized_attempts"] == 0 and has_question_supply:
        return {
            "type": "take_mock_exam",
            "label": "Take a timed mock exam",
            "reason": "Evaluate your preparation under timed exam conditions.",
            "subject_id": sid,
            "topic": None,
            "route": _safe_route("/dashboard/mock-exams", subject_id=sid),
            "evidence": {},
        }

    return None
