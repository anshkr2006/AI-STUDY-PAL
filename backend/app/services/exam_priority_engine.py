"""Intelligent Exam Priority Engine (Phase 8D).

Combines existing authoritative services without duplicating logic:
- adaptive_learning.build_topic_learning_profiles (mastery, quiz/adaptive, mistakes, revision)
- SyllabusAnalysis / SyllabusTopic (units, canonical topics, notes coverage)
- PyqAnalysis / PyqQuestion (deduplicated distinct-paper frequency & proportional marks)
- planner_engine survival-mode rule (effective_survival = survival_mode or days_remaining <= 7)

All weights are transparent product heuristics bounded in [0.0, 1.0].
Priority scores are NEVER presented as probabilities of exam appearance.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import re
from typing import Any

from app.models.document import StudyDocument
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.adaptive_learning import build_topic_learning_profiles
from app.services.topic_matcher import score_topic_similarity

EXAM_PRIORITY_WEIGHTS: dict[str, float] = {
    "pyq_importance": 0.35,
    "learning_gap": 0.35,
    "preparation_gap": 0.20,
    "staleness": 0.10,
}

_OR_ALTERNATIVE_RE = re.compile(r"\b(?:either|or\s+explain|or\s+write|or\s+derive|\bor\b)\b", re.IGNORECASE)
_EST_HOURS_BY_MODE = {
    "foundational": 1.25,
    "diagnostic": 1.0,
    "conceptual": 1.0,
    "concept_transfer": 0.75,
    "retention": 0.5,
    "application": 0.75,
}


def _plural(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n} {singular if n == 1 else (plural or singular + 's')}"


def _estimate_study_minutes(profile: dict[str, Any], coverage_score: float | None) -> int:
    """Return an explicitly labeled estimated study duration in minutes."""
    base_hours = _EST_HOURS_BY_MODE.get(str(profile.get("recommended_mode") or "conceptual"), 1.0)
    if coverage_score is not None and coverage_score < 0.20:
        base_hours += 0.5
    elif coverage_score is not None and coverage_score < 0.42:
        base_hours += 0.25
    if int(profile.get("unresolved_mistakes") or 0) >= 2:
        base_hours += 0.25
    # Round to nearest 15 minutes
    return int(round((base_hours * 60) / 15.0) * 15)


def _match_topic(raw: str, canon_names: list[str]) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return "Unclassified"
    for c in canon_names:
        if c.lower() == cleaned.lower():
            return c
    best_name, best_sc = cleaned, 0.0
    for c in canon_names:
        sc = score_topic_similarity(cleaned, c)
        if sc > best_sc:
            best_sc, best_name = sc, c
    return best_name if best_sc >= 0.72 else cleaned


def aggregate_pyq_evidence(
    user_id: int,
    subject_id: int,
    canon_names: list[str],
) -> tuple[dict[str, dict[str, Any]], int]:
    """Aggregate PYQ evidence safely without double-counting duplicate papers or marks.

    - Deduplicates papers by document_id (same PDF analyzed multiple times counts once).
    - Separates distinct paper appearances from raw question counts.
    - Splits multi-topic question marks proportionally so marks are not double-counted.
    - Marks 'OR'/either-or questions so alternatives aren't summed as compulsory marks.
    - Unknown marks remain None (never invented).
    """
    analyses = (
        PyqAnalysis.query.filter_by(user_id=user_id, subject_id=subject_id)
        .order_by(PyqAnalysis.created_at.desc(), PyqAnalysis.id.desc())
        .all()
    )
    if not analyses:
        return {}, 0

    latest_analysis = analyses[0]
    questions = PyqQuestion.query.filter_by(analysis_id=latest_analysis.id).all()
    if not questions:
        return {}, 0

    # Deduplicate distinct papers by document_id (or title+year fallback)
    paper_ids: set[Any] = set()
    paper_docs: dict[int, StudyDocument] = {}
    doc_ids = {q.document_id for q in questions if q.document_id is not None}
    if doc_ids:
        for d in StudyDocument.query.filter(StudyDocument.id.in_(doc_ids), StudyDocument.user_id == user_id).all():
            paper_docs[d.id] = d

    # Group questions by raw document_id first to build content signatures
    # so duplicate uploads with different filenames collapse, while distinct papers sharing title/year stay separate.
    raw_q_by_doc: dict[Any, list[str]] = {}
    for q in questions:
        raw_doc_key = q.document_id if q.document_id is not None else (q.document_title or "unknown")
        q_norm = re.sub(r"\s+", " ", (q.question_text or "").strip().lower()[:180])
        raw_q_by_doc.setdefault(raw_doc_key, []).append(q_norm)

    doc_content_sig: dict[Any, Any] = {}
    seen_content_sigs: dict[frozenset[str], Any] = {}
    for raw_doc_key, q_list in raw_q_by_doc.items():
        sig_set = frozenset(q_list)
        if sig_set not in seen_content_sigs:
            seen_content_sigs[sig_set] = raw_doc_key
        doc_content_sig[raw_doc_key] = seen_content_sigs[sig_set]

    seen_q_fingerprints: set[tuple[Any, str]] = set()
    by_topic: dict[str, dict[str, Any]] = {}

    for q in questions:
        doc_title = paper_docs[q.document_id].title if q.document_id in paper_docs else (q.document_title or "PYQ Paper")
        raw_doc_key = q.document_id if q.document_id is not None else (q.document_title or "unknown")
        doc_key = doc_content_sig[raw_doc_key]
        paper_ids.add(doc_key)
        q_norm = re.sub(r"\s+", " ", (q.question_text or "").strip().lower()[:180])
        if (doc_key, q_norm) in seen_q_fingerprints:
            continue
        seen_q_fingerprints.add((doc_key, q_norm))

        matched_raw = [q.topic_name] if q.topic_name else []
        matched_topics = list(dict.fromkeys(_match_topic(t, canon_names) for t in matched_raw if t and t != "Unclassified"))
        if not matched_topics:
            continue

        is_alt = bool(_OR_ALTERNATIVE_RE.search(q.question_text or "") and " or " in (q.question_text or "").lower())
        raw_marks = float(q.marks) if q.marks is not None else None
        # Proportional split across matched topics prevents double-counting
        split_marks = (raw_marks / len(matched_topics)) if (raw_marks is not None and not is_alt) else None
        doc_title = paper_docs[q.document_id].title if q.document_id in paper_docs else (q.document_title or "PYQ Paper")

        for t_name in matched_topics:
            b = by_topic.setdefault(
                t_name,
                {
                    "distinct_papers": set(),
                    "question_count": 0,
                    "repeated_count": 0,
                    "total_marks": None,
                    "has_unknown_marks": False,
                    "sources": [],
                },
            )
            b["distinct_papers"].add(doc_key)
            b["question_count"] += 1
            if q.repeat_group_id is not None:
                b["repeated_count"] += 1
            if split_marks is not None:
                b["total_marks"] = round((b["total_marks"] or 0.0) + split_marks, 1)
            elif raw_marks is None:
                b["has_unknown_marks"] = True
            if len(b["sources"]) < 4:
                b["sources"].append(
                    {
                        "document_title": doc_title,
                        "year": q.exam_year,
                        "page_number": q.page_number,
                        "marks": raw_marks,
                    }
                )

    result: dict[str, dict[str, Any]] = {}
    for t_name, b in by_topic.items():
        result[t_name] = {
            "distinct_papers_count": len(b["distinct_papers"]),
            "question_count": b["question_count"],
            "repeated_count": b["repeated_count"],
            "historical_marks": b["total_marks"],
            "has_unknown_marks": b["has_unknown_marks"],
            "sources": b["sources"],
        }
    return result, len(paper_ids)


def classify_exam_priority(
    priority_score: float,
    mastery_status: str,
    evidence_status: str,
    distinct_papers: int,
    unresolved_mistakes: int,
) -> str:
    """Deterministic student-friendly priority tier."""
    if mastery_status == "strong" and evidence_status != "stale_evidence" and unresolved_mistakes == 0:
        return "revision_ready"
    if priority_score >= 0.60 or (mastery_status == "weak" and distinct_papers >= 2):
        return "critical"
    if priority_score >= 0.42:
        return "high"
    if priority_score >= 0.24:
        return "medium"
    return "low"


def _recommended_action_for(topic: dict[str, Any]) -> tuple[str, str]:
    """Return (label, route) for the single clearest next action."""
    if int(topic.get("unresolved_mistakes") or 0) > 0:
        return "Review mistakes", "/dashboard/mistakes"
    if int(topic.get("revision_cards_due") or 0) > 0:
        return "Revise flashcards", "/dashboard/revision"
    cov = topic.get("coverage_score")
    if cov is not None and cov < 0.20:
        return "Upload or view study materials", "/dashboard/materials"
    return "Practise now", "/dashboard/adaptive"


def compute_exam_priorities(
    user_id: int,
    *,
    subject_id: int | None = None,
    exam_date_str: str | None = None,
    daily_hours: float = 3.0,
    revision_reserve_hours: float = 0.0,
    total_marks: float | None = None,
    target_marks: float | None = None,
    survival_mode: bool = False,
) -> dict[str, Any]:
    """Compute ranked, explainable Exam Priorities for one or all user subjects."""
    today = datetime.now(timezone.utc).date()
    parsed_exam_date: date | None = None
    if exam_date_str:
        parsed_exam_date = date.fromisoformat(exam_date_str)

    subj_q = Subject.query.filter_by(user_id=user_id)
    if subject_id is not None:
        subj_q = subj_q.filter_by(id=subject_id)
    subjects = subj_q.order_by(Subject.name.asc()).all()

    if not subjects:
        return {
            "topics": [],
            "summary": {
                "total_topics": 0,
                "critical_count": 0,
                "high_count": 0,
                "needs_practice_count": 0,
                "revision_ready_count": 0,
                "estimated_total_hours": 0.0,
                "total_analyzed_papers": 0,
            },
            "exam_context": {
                "exam_date": parsed_exam_date.isoformat() if parsed_exam_date else None,
                "days_remaining": None,
                "daily_hours": daily_hours,
                "available_hours": None,
                "revision_reserve_hours": revision_reserve_hours,
                "effective_survival_mode": survival_mode,
                "total_marks": total_marks,
                "target_marks": target_marks,
                "is_past_exam": False,
            },
            "weights": EXAM_PRIORITY_WEIGHTS,
        }

    # Resolve exam date from explicit input or subject's stored exam_date (earliest upcoming)
    if parsed_exam_date is None:
        subj_dates = [s.exam_date for s in subjects if getattr(s, "exam_date", None)]
        if subj_dates:
            parsed_exam_date = min(subj_dates)

    days_remaining: int | None = None
    is_past_exam = False
    if parsed_exam_date is not None:
        delta = (parsed_exam_date - today).days
        if delta < 0:
            is_past_exam = True
            days_remaining = 0
        else:
            # Exam day excluded by default (consistent with planner_engine.py)
            days_remaining = delta

    effective_survival = bool(survival_mode or (days_remaining is not None and days_remaining <= 7))
    raw_budget = (days_remaining * max(0.0, daily_hours)) if days_remaining is not None else None
    available_hours = (
        round(max(0.0, raw_budget - max(0.0, revision_reserve_hours)), 2)
        if raw_budget is not None
        else None
    )

    profile_res = build_topic_learning_profiles(user_id, subject_id=subject_id)
    profiles = profile_res["profiles"]

    # Map unit names & syllabus coverage scores per subject
    unit_map: dict[tuple[int, str], str] = {}
    cov_map: dict[tuple[int, str], float] = {}
    canon_by_subj: dict[int, list[str]] = {}
    for s in subjects:
        latest = (
            SyllabusAnalysis.query.filter_by(user_id=user_id, subject_id=s.id)
            .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
            .first()
        )
        if not latest:
            continue
        for t in SyllabusTopic.query.filter_by(analysis_id=latest.id).all():
            name = (t.topic_name or "").strip()
            if name:
                canon_by_subj.setdefault(s.id, []).append(name)
                if t.unit_name:
                    unit_map[(s.id, name)] = t.unit_name
                if t.coverage_score is not None:
                    cov_map[(s.id, name)] = float(t.coverage_score)

    pyq_by_subj: dict[int, dict[str, dict[str, Any]]] = {}
    papers_by_subj: dict[int, int] = {}
    total_papers_all = 0
    for s in subjects:
        agg, p_count = aggregate_pyq_evidence(user_id, s.id, canon_by_subj.get(s.id, []))
        pyq_by_subj[s.id] = agg
        papers_by_subj[s.id] = p_count
        total_papers_all += p_count

    ranked: list[dict[str, Any]] = []
    for p in profiles:
        sid = int(p["subject_id"])
        t_name = str(p["canonical_topic"])
        pyq_info = pyq_by_subj.get(sid, {}).get(t_name, {})
        total_papers = papers_by_subj.get(sid, 0)
        distinct_papers = int(pyq_info.get("distinct_papers_count") or 0)
        hist_marks = pyq_info.get("historical_marks")
        cov_score = cov_map.get((sid, t_name), p.get("syllabus_coverage"))

        # Component A: PYQ Importance [0, 1] (distinguish missing PYQs from zero frequency)
        pyq_available = total_papers > 0
        if pyq_available and distinct_papers > 0:
            paper_ratio = min(1.0, distinct_papers / float(total_papers))
            marks_bonus = min(0.30, (float(hist_marks) / 25.0) * 0.30) if hist_marks is not None else 0.0
            pyq_comp = min(1.0, 0.70 * paper_ratio + marks_bonus)
        else:
            pyq_comp = 0.0

        # Component B: Learning Gap [0, 1] (combined independent accuracy, small-sample dampened, no double-counting)
        quiz_tot = int(p["quiz_total"] or 0)
        quiz_cor = int(p["quiz_correct"] or 0)
        adp_tot = int(p["adaptive_independent_total"] or 0)
        adp_cor = int(p["adaptive_independent_correct"] or 0)
        tot_ind = quiz_tot + adp_tot
        eff_acc = (
            round(((quiz_cor + adp_cor) / float(tot_ind)) * 100.0, 1)
            if tot_ind > 0
            else None
        )
        conf_scale = min(1.0, tot_ind / 3.0)
        weakness_part = ((100.0 - float(eff_acc)) / 100.0) * conf_scale if (eff_acc is not None and tot_ind > 0) else 0.0
        mistake_part = min(0.65, int(p["unresolved_mistakes"] or 0) * 0.16 + int(p["repeated_mistakes"] or 0) * 0.18)
        # Use max() rather than adding weakness + mistake bonus so a single wrong quiz answer is never double-counted
        learning_comp = min(1.0, max(weakness_part, mistake_part))

        # Component C: Preparation Gap [0, 1] (coverage gap + untested + revision due)
        cov_gap = (1.0 - max(0.0, min(1.0, float(cov_score)))) if cov_score is not None else 0.0
        untested_boost = 0.40 if p["mastery_status"] == "untested" else 0.0
        rev_boost = min(0.35, int(p["revision_cards_due"] or 0) * 0.18)
        prep_comp = min(1.0, 0.55 * cov_gap + untested_boost + rev_boost)

        # Component D: Staleness [0, 1]
        days_since = p.get("days_since_independent")
        stale_comp = min(1.0, float(days_since) / 21.0) if (days_since is not None and tot_ind > 0) else 0.0

        # When no PYQs exist for the subject, re-normalize remaining weights so missing PYQs
        # do not unfairly suppress priority compared to subjects with uploaded papers.
        if pyq_available:
            raw_score = (
                EXAM_PRIORITY_WEIGHTS["pyq_importance"] * pyq_comp
                + EXAM_PRIORITY_WEIGHTS["learning_gap"] * learning_comp
                + EXAM_PRIORITY_WEIGHTS["preparation_gap"] * prep_comp
                + EXAM_PRIORITY_WEIGHTS["staleness"] * stale_comp
            )
        else:
            active_w = (
                EXAM_PRIORITY_WEIGHTS["learning_gap"]
                + EXAM_PRIORITY_WEIGHTS["preparation_gap"]
                + EXAM_PRIORITY_WEIGHTS["staleness"]
            )
            raw_score = (
                (EXAM_PRIORITY_WEIGHTS["learning_gap"] / active_w) * learning_comp
                + (EXAM_PRIORITY_WEIGHTS["preparation_gap"] / active_w) * prep_comp
                + (EXAM_PRIORITY_WEIGHTS["staleness"] / active_w) * stale_comp
            )
        priority_score = round(min(1.0, raw_score), 4)

        tier = classify_exam_priority(
            priority_score,
            str(p["mastery_status"]),
            str(p["evidence_status"]),
            distinct_papers,
            int(p["unresolved_mistakes"] or 0),
        )
        est_minutes = _estimate_study_minutes(p, cov_score)

        # Evidence-grounded explanation bullets
        reasons: list[str] = []
        if total_papers > 0 and distinct_papers > 0:
            line = f"Appeared in {distinct_papers} of {total_papers} analyzed PYQ paper{'s' if total_papers != 1 else ''}"
            if hist_marks is not None:
                line += f" (~{hist_marks} historical marks allocated)"
            reasons.append(line + ".")
        elif total_papers == 0:
            reasons.append("No analyzed PYQ papers yet for this subject.")
        if tot_ind > 0 and eff_acc is not None:
            reasons.append(f"Independent accuracy is {eff_acc}% across {_plural(tot_ind, 'question')}.")
        else:
            reasons.append("No quiz attempts recorded yet for this topic.")
        if int(p["unresolved_mistakes"] or 0) > 0:
            reasons.append(f"{_plural(int(p['unresolved_mistakes']), 'unresolved mistake')} in Mistake Notebook.")
        if cov_score is not None:
            pct = round(cov_score * 100)
            if pct < 20:
                reasons.append(f"Notes coverage is missing ({pct}%).")
            elif pct < 42:
                reasons.append(f"Notes partially cover this topic ({pct}%).")
            else:
                reasons.append(f"Notes cover this topic well ({pct}%).")
        if int(p["revision_cards_due"] or 0) > 0:
            reasons.append(f"{_plural(int(p['revision_cards_due']), 'Smart Revision card')} due today.")

        entry = {
            "subject_id": sid,
            "subject_name": p["subject_name"],
            "canonical_topic": t_name,
            "unit_name": unit_map.get((sid, t_name)),
            "priority_score": priority_score,
            "priority_tier": tier,
            "mastery_status": p["mastery_status"],
            "evidence_status": p["evidence_status"],
            "quiz_accuracy": p["quiz_accuracy"],
            "quiz_total": p["quiz_total"],
            "unresolved_mistakes": p["unresolved_mistakes"],
            "repeated_mistakes": p["repeated_mistakes"],
            "revision_cards_due": p["revision_cards_due"],
            "coverage_score": round(cov_score, 3) if cov_score is not None else None,
            "pyq_evidence": {
                "pyq_available": pyq_available,
                "total_analyzed_papers": total_papers,
                "distinct_papers_count": distinct_papers,
                "question_count": int(pyq_info.get("question_count") or 0),
                "historical_marks": hist_marks,
                "has_unknown_marks": bool(pyq_info.get("has_unknown_marks")),
                "sources": pyq_info.get("sources") or [],
            },
            "estimated_minutes": est_minutes,
            "estimated_duration_label": f"~{est_minutes} min (est.)",
            "recommended_mode": p["recommended_mode"],
            "recommended_difficulty": p["recommended_difficulty"],
            "effective_accuracy": eff_acc,
            "independent_attempts_total": tot_ind,
            "reasons": reasons,
            "score_breakdown": {
                "pyq_available": pyq_available,
                "pyq_importance": round(pyq_comp, 3),
                "learning_gap": round(learning_comp, 3),
                "preparation_gap": round(prep_comp, 3),
                "staleness": round(stale_comp, 3),
            },
        }
        action_label, action_route = _recommended_action_for(entry)
        entry["recommended_action"] = {"label": action_label, "route": action_route}
        ranked.append(entry)

    # Deterministic tie-breaking: score desc, distinct papers desc, name asc
    ranked.sort(
        key=lambda x: (
            -x["priority_score"],
            -x["pyq_evidence"]["distinct_papers_count"],
            x["subject_name"],
            x["canonical_topic"],
        )
    )

    total_est_hours = round(sum(t["estimated_minutes"] for t in ranked) / 60.0, 2)
    return {
        "topics": ranked,
        "summary": {
            "total_topics": len(ranked),
            "critical_count": sum(1 for t in ranked if t["priority_tier"] == "critical"),
            "high_count": sum(1 for t in ranked if t["priority_tier"] == "high"),
            "needs_practice_count": sum(1 for t in ranked if t["priority_tier"] in ("critical", "high", "medium")),
            "revision_ready_count": sum(1 for t in ranked if t["priority_tier"] == "revision_ready"),
            "estimated_total_hours": total_est_hours,
            "total_analyzed_papers": total_papers_all,
        },
        "exam_context": {
            "exam_date": parsed_exam_date.isoformat() if parsed_exam_date else None,
            "days_remaining": days_remaining,
            "daily_hours": round(daily_hours, 2),
            "available_hours": available_hours,
            "revision_reserve_hours": round(revision_reserve_hours, 2),
            "effective_survival_mode": effective_survival,
            "total_marks": total_marks,
            "target_marks": target_marks,
            "is_past_exam": is_past_exam,
        },
        "weights": EXAM_PRIORITY_WEIGHTS,
    }


def build_time_budget_preview(data: dict[str, Any]) -> dict[str, Any]:
    """Group ranked topics strictly within the student's available preparation budget (read-only)."""
    ctx = data["exam_context"]
    budget_hours = ctx.get("available_hours")
    budget_mins = int(round(budget_hours * 60)) if budget_hours is not None else None
    used_mins = 0

    study_first: list[dict[str, Any]] = []
    practise_next: list[dict[str, Any]] = []
    quick_revision: list[dict[str, Any]] = []
    remaining_topics: list[dict[str, Any]] = []

    for t in data["topics"]:
        est = int(t["estimated_minutes"])
        fits = budget_mins is None or (used_mins + est <= budget_mins)
        if not fits:
            remaining_topics.append(t)
            continue
        used_mins += est
        if t["priority_tier"] == "revision_ready":
            quick_revision.append(t)
        elif t["priority_tier"] in ("critical", "high"):
            study_first.append(t)
        else:
            practise_next.append(t)

    return {
        "exam_context": ctx,
        "budget_hours": budget_hours,
        "allocated_hours": round(used_mins / 60.0, 2),
        "unallocated_hours": (
            round(max(0.0, budget_hours - used_mins / 60.0), 2)
            if budget_hours is not None
            else None
        ),
        "groups": {
            "study_first": study_first,
            "practise_next": practise_next,
            "quick_revision": quick_revision,
            "remaining_topics": remaining_topics,
        },
        "capacity_warning": (
            f"Estimated workload ({data['summary']['estimated_total_hours']}h) exceeds your available budget ({budget_hours}h). "
            "Focus on Study First topics first; remaining topics are not marked safe to skip."
            if (budget_mins is not None and len(remaining_topics) > 0)
            else None
        ),
        "persisted": False,
    }


def get_exam_priority_dashboard_summary(user_id: int) -> dict[str, Any]:
    """Compact summary for Dashboard 'Your Exam Priorities' card."""
    res = compute_exam_priorities(user_id)
    ctx = res["exam_context"]
    summ = res["summary"]
    return {
        "total_topics": summ["total_topics"],
        "critical_count": summ["critical_count"],
        "high_count": summ["high_count"],
        "revision_ready_count": summ["revision_ready_count"],
        "estimated_total_hours": summ["estimated_total_hours"],
        "days_remaining": ctx["days_remaining"],
        "exam_date": ctx["exam_date"],
        "effective_survival_mode": ctx["effective_survival_mode"],
        "top_topic": res["topics"][0]["canonical_topic"] if res["topics"] else None,
    }
