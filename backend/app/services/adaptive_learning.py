"""Explainable, evidence-grounded Adaptive Learning Engine (Phase 8C).

Reuses:
- weakness_engine.classify_mastery_status (single authoritative mastery label)
- topic_matcher.score_topic_similarity (canonical topic matching)
- mistake_service.compute_question_fingerprint (deduplication & transfer detection)
- MistakeRecord / MistakeOccurrence (never double-counted with ordinary quizzes)
- RevisionCard (SM-2 due state & last reviewed date)
- QuizAttempt / QuizResponse / QuizQuestionBank (independent practice evidence)

All priority weights are transparent product heuristics bounded in [0.0, 1.0].
"""

from __future__ import annotations

from datetime import datetime, timezone
import random
import re
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.adaptive import (
    ADAPTIVE_DIFFICULTIES,
    AdaptiveSession,
    AdaptiveSessionItem,
)
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeOccurrence, MistakeRecord
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.services.mistake_service import compute_question_fingerprint
from app.services.quiz_generator import generate_grounded_mcqs, validate_mcq_payload
from app.services.topic_matcher import score_topic_similarity
from app.services.weakness_engine import MIN_QUESTIONS_FOR_STRONG, classify_mastery_status

PRIORITY_WEIGHTS: dict[str, float] = {
    "weakness": 0.30,
    "repeated_mistakes": 0.25,
    "trend_decline": 0.15,
    "staleness": 0.12,
    "revision_due": 0.10,
    "diagnostic_exposure": 0.08,
}

STALE_DAYS_THRESHOLD = 14
MAX_SESSION_SIZE = 20
_OVERLAP_STOPWORDS = frozenset(
    {
        "the", "a", "an", "is", "are", "was", "were", "in", "on", "of", "to",
        "for", "with", "and", "or", "by", "from", "that", "this", "which",
        "what", "when", "where", "who", "how", "why", "does", "do", "did",
    }
)
_WORD_RE = re.compile(r"[a-z0-9]+")
_CONCEPT_GENERIC_WORDS = _OVERLAP_STOPWORDS | frozenset(
    {
        "memory", "algorithm", "metric", "system", "data", "value", "type",
        "method", "process", "concept", "following", "statement", "true",
        "false", "correct", "incorrect", "used", "using", "between",
        "under", "over", "main", "most", "least", "called", "known",
        "refers", "means", "allows", "requires", "provides", "happens",
        "scheduling", "database", "computer", "network", "electronics",
    }
)


def _plural(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n} {singular if n == 1 else (plural or singular + 's')}"


def _concept_anchors(text: str) -> set[str]:
    """Extract specific domain entity tokens (e.g., dram, capacitor, refresh, fcfs, 3nf)."""
    return {
        w
        for w in _WORD_RE.findall((text or "").lower())
        if len(w) >= 3 and w not in _CONCEPT_GENERIC_WORDS
    }


def _question_intent(text: str) -> str:
    s = (text or "").strip().lower()
    if s.startswith("why ") or "why does" in s or "why is" in s:
        return "why"
    if "what happens" in s or "effect of" in s or "if the" in s:
        return "application"
    if "compare" in s or "difference" in s or "whereas" in s:
        return "comparison"
    if s.startswith("how ") or "calculate" in s or "compute" in s:
        return "how"
    return "identification"


def classify_practice_relation(
    candidate_text: str,
    candidate_answer: str,
    candidate_fp: str,
    past_mistakes: list[tuple[str, str, str]],
    *,
    is_untested: bool = False,
    is_stale_strong: bool = False,
) -> tuple[str, bool, bool]:
    """Classify a candidate question accurately against past mistakes.

    Returns (classification, is_concept_transfer, is_identical_retry) where classification is one of:
    - 'exact_retry'
    - 'concept_transfer'  (shared specific concept entity/anchor with different wording/intent)
    - 'related_topic'     (same broad topic, different tested concept — e.g. FCFS convoy vs SJF metric)
    - 'diagnostic'        (untested topic)
    - 'retention'         (stale previously strong topic)
    """
    if not past_mistakes:
        if is_stale_strong:
            return "retention", False, False
        if is_untested:
            return "diagnostic", False, False
        return "related_topic", False, False

    for m_fp, m_text, _m_ans in past_mistakes:
        if candidate_fp == m_fp or _jaccard_overlap(candidate_text, m_text) >= 0.80:
            return "exact_retry", False, True

    cand_anchors = _concept_anchors(f"{candidate_text} {candidate_answer}")
    cand_intent = _question_intent(candidate_text)
    for _m_fp, m_text, m_ans in past_mistakes:
        m_anchors = _concept_anchors(f"{m_text} {m_ans}")
        shared = cand_anchors & m_anchors
        m_intent = _question_intent(m_text)
        # Valid concept transfer requires genuine shared entity/anchor (not just topic name)
        if len(shared) >= 2 or (len(shared) >= 1 and cand_intent != m_intent):
            return "concept_transfer", True, False

    return "related_topic", False, False


def _load_subject_document_pages(user_id: int, subject_ids: list[int]) -> dict[int, list[dict[str, object]]]:
    """Load extracted pages from non-syllabus uploaded documents for bounded offline generation."""
    if not subject_ids:
        return {}
    rows = (
        db.session.query(DocumentPage, StudyDocument)
        .join(StudyDocument, DocumentPage.document_id == StudyDocument.id)
        .filter(
            StudyDocument.user_id == user_id,
            StudyDocument.subject_id.in_(subject_ids),
            StudyDocument.extraction_status == "completed",
            StudyDocument.category != "syllabus",
        )
        .order_by(StudyDocument.subject_id.asc(), DocumentPage.document_id.asc(), DocumentPage.page_number.asc())
        .all()
    )
    by_subj: dict[int, list[dict[str, object]]] = {}
    for page, doc in rows:
        page_text = (page.text_content or "").strip()
        if not page_text:
            continue
        by_subj.setdefault(doc.subject_id, []).append(
            {
                "document_id": doc.id,
                "document_title": doc.title,
                "category": doc.category,
                "page_number": page.page_number,
                "text_content": page_text,
            }
        )
    return by_subj


class AdaptiveItemAlreadySubmittedError(Exception):
    """Raised when an adaptive session item has already been graded."""


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _jaccard_overlap(text_a: str, text_b: str) -> float:
    toks_a = {w for w in _WORD_RE.findall((text_a or "").lower()) if w not in _OVERLAP_STOPWORDS}
    toks_b = {w for w in _WORD_RE.findall((text_b or "").lower()) if w not in _OVERLAP_STOPWORDS}
    if not toks_a or not toks_b:
        return 0.0
    return len(toks_a & toks_b) / len(toks_a | toks_b)


def _match_canonical_topic(raw_topic: str, canon_names: list[str]) -> str:
    cleaned = (raw_topic or "").strip()
    if not cleaned:
        return "General"
    for c in canon_names:
        if c.lower() == cleaned.lower():
            return c
    best_name = cleaned
    best_score = 0.0
    for c in canon_names:
        sc = score_topic_similarity(cleaned, c)
        if sc > best_score:
            best_score = sc
            best_name = c
    return best_name if best_score >= 0.72 else cleaned


def _question_template_key(q_text: str) -> str:
    """Normalize a question stem, collapsing cosmetic rewordings and numerical calculation variants."""
    s = (q_text or "").lower().strip()
    if not s:
        return ""
    num_matches = re.findall(r"\b\d+(?:\.\d+)?\b", s)
    is_numerical_variant = bool(
        len(num_matches) >= 2
        or re.search(r"\b(?:calculate|compute|solve|find|determine|how many|what is the value)\b", s)
        or re.search(r"\d\s*(?:%|ms|hz|kb|mb|gb|bits?|bytes?)\b", s)
    )
    if is_numerical_variant:
        s = re.sub(r"\b\d+(?:\.\d+)?\b", "<num>", s)
    s = re.sub(r"[^a-z0-9<> ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _learning_objective_key(q_text: str, difficulty: str) -> tuple[str, str, str]:
    intent = _question_intent(q_text or "")
    anchors = ",".join(sorted(_concept_anchors(q_text or ""))[:3])
    return (intent, (difficulty or "medium").lower(), anchors)


def detect_learning_trajectory(outcomes: list[tuple[datetime, bool]]) -> dict[str, Any]:
    """Detect deterministic trend from chronologically ordered independent outcomes."""
    ordered = sorted(outcomes, key=lambda pair: pair[0])
    n = len(ordered)
    if n < 3:
        return {
            "status": "insufficient_evidence",
            "earlier_accuracy": None,
            "recent_accuracy": None,
            "delta": None,
            "alternation_rate": 0.0,
            "sample_count": n,
            "explanation": f"More independent questions needed ({n}/3) to determine a reliable learning trend.",
        }

    bools = [bool(ok) for _, ok in ordered]
    mid = n // 2
    earlier = bools[:mid]
    recent = bools[mid:]
    e_acc = round((sum(1 for x in earlier if x) / len(earlier)) * 100.0, 1)
    r_acc = round((sum(1 for x in recent if x) / len(recent)) * 100.0, 1)
    delta = round(r_acc - e_acc, 1)
    flips = sum(1 for i in range(1, n) if bools[i] != bools[i - 1])
    alt_rate = round(flips / max(1, n - 1), 3)
    recent_misses = sum(1 for x in recent if not x)

    if n >= 4 and alt_rate >= 0.75 and abs(delta) < 25.0:
        status = "inconsistent"
        explanation = "Your recent answers alternate between correct and incorrect across attempts."
    elif delta >= 25.0:
        status = "improving"
        explanation = f"Your recent performance is improving ({e_acc}% earlier to {r_acc}% recently)."
    elif delta <= -25.0 and not (n >= 4 and recent_misses <= 1 and sum(1 for x in bools if x) / n >= 0.75):
        status = "declining"
        explanation = f"Your recent performance declined ({e_acc}% earlier to {r_acc}% recently)."
    else:
        status = "stable"
        explanation = f"Performance is stable at {r_acc}% in recent independent attempts."

    return {
        "status": status,
        "earlier_accuracy": e_acc,
        "recent_accuracy": r_acc,
        "delta": delta,
        "alternation_rate": alt_rate,
        "sample_count": n,
        "explanation": explanation,
    }


def _recommend_difficulty(
    *,
    mastery_status: str,
    evidence_status: str,
    total_independent: int,
    independent_questions: int,
    repeated_exposures: int,
    unresolved_repeated: int,
    unresolved_mistakes: int,
    improving_mistakes: int,
    accuracy: float | None,
    trajectory_status: str = "insufficient_evidence",
    by_difficulty: dict[str, list[int]] | None = None,
) -> tuple[str, str]:
    """Return (difficulty_level, difficulty_mode_label) with anti-oscillation and anti-farming rules."""
    if total_independent == 0 or independent_questions == 0:
        return "easy", "diagnostic"
    if unresolved_repeated >= 1 or (mastery_status == "weak" and independent_questions >= 2):
        return "easy", "foundational"
    if mastery_status == "strong" and evidence_status == "stale_evidence":
        return "medium", "retention"
    if mastery_status == "strong" and independent_questions >= MIN_QUESTIONS_FOR_STRONG:
        # Prevent repeated easy-question farming from staying on easy or jumping straight to hard
        if by_difficulty:
            med_tot = by_difficulty.get("medium", [0, 0])[1]
            hard_tot = by_difficulty.get("hard", [0, 0])[1]
            if med_tot == 0 and hard_tot == 0:
                return "medium", "conceptual"
        if unresolved_mistakes >= 2 or trajectory_status == "declining":
            return "medium", "conceptual"
        return "hard", "application"
    if improving_mistakes >= 1:
        return "medium", "concept_transfer"
    if independent_questions < 2 and repeated_exposures >= 2:
        return "easy", "diagnostic"
    if accuracy is not None and accuracy < 60.0 and independent_questions == 1:
        return "easy", "foundational"
    return "medium", "conceptual"


def build_topic_learning_profiles(
    user_id: int,
    *,
    subject_id: int | None = None,
) -> dict[str, Any]:
    """Build deterministic per-user, per-subject, canonical-topic learning profiles."""
    subj_q = Subject.query.filter_by(user_id=user_id)
    if subject_id is not None:
        subj_q = subj_q.filter_by(id=subject_id)
    subjects = subj_q.order_by(Subject.name.asc()).all()
    if not subjects:
        return {
            "profiles": [],
            "weights": PRIORITY_WEIGHTS,
            "stale_days_threshold": STALE_DAYS_THRESHOLD,
        }
    subj_ids = [s.id for s in subjects]
    subj_map = {s.id: s for s in subjects}

    # Latest syllabus canonical topics & coverage per subject
    canon_by_subj: dict[int, list[str]] = {sid: [] for sid in subj_ids}
    coverage_by_key: dict[tuple[int, str], float] = {}
    analyses = (
        SyllabusAnalysis.query.filter(
            SyllabusAnalysis.user_id == user_id,
            SyllabusAnalysis.subject_id.in_(subj_ids),
        )
        .order_by(SyllabusAnalysis.created_at.desc(), SyllabusAnalysis.id.desc())
        .all()
    )
    seen_analysis_subj: set[int] = set()
    for an in analyses:
        if an.subject_id in seen_analysis_subj:
            continue
        seen_analysis_subj.add(an.subject_id)
        for t in SyllabusTopic.query.filter_by(analysis_id=an.id).all():
            name = (t.topic_name or "").strip()
            if name:
                canon_by_subj[an.subject_id].append(name)
                if t.coverage_score is not None:
                    coverage_by_key[(an.subject_id, name)] = float(t.coverage_score)

    buckets: dict[tuple[int, str], dict[str, Any]] = {}

    def ensure_bucket(sid: int, raw_topic: str) -> dict[str, Any]:
        topic = _match_canonical_topic(raw_topic, canon_by_subj.get(sid, []))
        key = (sid, topic)
        if key not in buckets:
            buckets[key] = {
                "subject_id": sid,
                "subject_name": subj_map[sid].name if sid in subj_map else "",
                "canonical_topic": topic,
                "quiz_total": 0,
                "quiz_correct": 0,
                "quiz_incorrect": 0,
                "quiz_skipped": 0,
                "distinct_question_ids": set(),
                "independent_outcomes": {},  # template_key -> (dt, is_correct) first chronological exposure
                "learning_objectives": set(),
                "attempt_scores": [],  # list[(dt, pct)]
                "by_difficulty": {"easy": [0, 0], "medium": [0, 0], "hard": [0, 0]},
                "adaptive_independent_total": 0,
                "adaptive_independent_correct": 0,
                "adaptive_retry_total": 0,
                "unresolved_mistakes": 0,
                "improving_mistakes": 0,
                "resolved_mistakes": 0,
                "repeated_mistakes": 0,
                "unresolved_repeated_mistakes": 0,
                "retry_total": 0,
                "retry_correct": 0,
                "last_independent_at": None,
                "last_revision_at": None,
                "revision_cards_total": 0,
                "revision_cards_due": 0,
                "revision_success_count": 0,
                "available_bank_questions": 0,
                "syllabus_coverage": coverage_by_key.get(key),
            }
        return buckets[key]

    # Seed syllabus canonical topics
    for sid, t_list in canon_by_subj.items():
        for t in t_list:
            ensure_bucket(sid, t)

    # Count uploaded non-syllabus documents with completed extraction (lightweight, NO generation!)
    doc_page_counts: dict[int, int] = {sid: 0 for sid in subj_ids}
    for sid, cnt in (
        db.session.query(StudyDocument.subject_id, db.func.count(DocumentPage.id))
        .join(DocumentPage, DocumentPage.document_id == StudyDocument.id)
        .filter(
            StudyDocument.user_id == user_id,
            StudyDocument.subject_id.in_(subj_ids),
            StudyDocument.extraction_status == "completed",
            StudyDocument.category != "syllabus",
        )
        .group_by(StudyDocument.subject_id)
        .all()
    ):
        doc_page_counts[sid] = int(cnt or 0)

    # Seed question bank availability & map by id for template/objective tracking
    bank_rows = QuizQuestionBank.query.filter(
        QuizQuestionBank.user_id == user_id,
        QuizQuestionBank.subject_id.in_(subj_ids),
    ).all()
    bank_by_id: dict[int, QuizQuestionBank] = {}
    for q in bank_rows:
        bank_by_id[q.id] = q
        b = ensure_bucket(q.subject_id, q.topic_name)
        b["available_bank_questions"] += 1

    # Ordinary submitted quizzes (independent practice)
    attempts = (
        QuizAttempt.query.options(selectinload(QuizAttempt.responses))
        .filter(
            QuizAttempt.user_id == user_id,
            QuizAttempt.subject_id.in_(subj_ids),
            QuizAttempt.status == "submitted",
        )
        .order_by(QuizAttempt.submitted_at.asc(), QuizAttempt.id.asc())
        .all()
    )
    for att in attempts:
        b = ensure_bucket(att.subject_id, att.topic_name)
        att_dt = _as_utc(att.submitted_at or att.created_at) or _now_utc()
        b["attempt_scores"].append((att_dt, float(att.score_percent or 0.0)))
        if b["last_independent_at"] is None or att_dt > b["last_independent_at"]:
            b["last_independent_at"] = att_dt
        diff_key = (att.difficulty or "medium").lower()
        if diff_key not in b["by_difficulty"]:
            diff_key = "medium"

        if att.responses:
            for r in att.responses:
                b["quiz_total"] += 1
                b["distinct_question_ids"].add(r.question_id)
                b["by_difficulty"][diff_key][1] += 1
                q_row = bank_by_id.get(r.question_id)
                q_txt = q_row.question_text if q_row else f"qid:{r.question_id}"
                q_diff = (q_row.difficulty if q_row else diff_key) or diff_key
                tmpl = _question_template_key(q_txt) or f"qid:{r.question_id}"
                b["learning_objectives"].add(_learning_objective_key(q_txt, q_diff))
                if r.is_correct is True:
                    b["quiz_correct"] += 1
                    b["by_difficulty"][diff_key][0] += 1
                    if tmpl not in b["independent_outcomes"]:
                        b["independent_outcomes"][tmpl] = (att_dt, True)
                elif r.selected_index is None:
                    b["quiz_skipped"] += 1
                else:
                    b["quiz_incorrect"] += 1
                    if tmpl not in b["independent_outcomes"]:
                        b["independent_outcomes"][tmpl] = (att_dt, False)
        else:
            b["quiz_total"] += int(att.total_questions or 0)
            b["quiz_correct"] += int(att.correct_count or 0)
            b["quiz_incorrect"] += max(0, int(att.total_questions or 0) - int(att.correct_count or 0))

    # Adaptive items (exclude identical retries from independent evidence; track retry count separately)
    adaptive_items = (
        AdaptiveSessionItem.query.join(AdaptiveSession, AdaptiveSessionItem.session_id == AdaptiveSession.id)
        .filter(
            AdaptiveSession.user_id == user_id,
            AdaptiveSessionItem.subject_id.in_(subj_ids),
            AdaptiveSessionItem.submitted_at.isnot(None),
        )
        .order_by(AdaptiveSessionItem.submitted_at.asc(), AdaptiveSessionItem.id.asc())
        .all()
    )
    for item in adaptive_items:
        b = ensure_bucket(item.subject_id, item.canonical_topic)
        if item.is_identical_retry:
            b["adaptive_retry_total"] += 1
            continue
        b["adaptive_independent_total"] += 1
        if item.is_correct:
            b["adaptive_independent_correct"] += 1
        dt = _as_utc(item.submitted_at) or _now_utc()
        if b["last_independent_at"] is None or dt > b["last_independent_at"]:
            b["last_independent_at"] = dt
        tmpl = _question_template_key(item.question_text) or f"adp:{item.fingerprint}"
        b["learning_objectives"].add(_learning_objective_key(item.question_text, item.difficulty))
        if item.source_question_id:
            b["distinct_question_ids"].add(item.source_question_id)
        if tmpl not in b["independent_outcomes"] and item.is_correct is not None:
            b["independent_outcomes"][tmpl] = (dt, bool(item.is_correct))

    # Mistake Notebook signals (kept separate from ordinary quiz counts)
    mistakes = MistakeRecord.query.filter(
        MistakeRecord.user_id == user_id,
        MistakeRecord.subject_id.in_(subj_ids),
    ).all()
    for m in mistakes:
        b = ensure_bucket(m.subject_id, m.canonical_topic)
        if m.status == "unresolved":
            b["unresolved_mistakes"] += 1
            if m.mistake_count >= 2:
                b["unresolved_repeated_mistakes"] += 1
        elif m.status == "improving":
            b["improving_mistakes"] += 1
        elif m.status == "resolved":
            b["resolved_mistakes"] += 1
        if m.mistake_count >= 2:
            b["repeated_mistakes"] += 1
        b["retry_total"] += int(m.retry_count or 0)
        b["retry_correct"] += int(m.successful_retry_count or 0)

    # Smart Revision cards
    now = _now_utc()
    today = now.date()
    cards = RevisionCard.query.filter(
        RevisionCard.user_id == user_id,
        RevisionCard.subject_id.in_(subj_ids),
    ).all()
    for c in cards:
        b = ensure_bucket(c.subject_id, c.topic_name)
        b["revision_cards_total"] += 1
        if c.next_review_date and c.next_review_date <= today:
            b["revision_cards_due"] += 1
        rev_dt = _as_utc(c.last_reviewed_at)
        if rev_dt and (b["last_revision_at"] is None or rev_dt > b["last_revision_at"]):
            b["last_revision_at"] = rev_dt
        if int(c.repetitions or 0) >= 1 and rev_dt is not None:
            b["revision_success_count"] += 1

    profiles: list[dict[str, Any]] = []
    for b in buckets.values():
        quiz_total = b["quiz_total"]
        quiz_acc = round((b["quiz_correct"] / quiz_total) * 100.0, 1) if quiz_total > 0 else None

        # Recent accuracy from last 3 attempts
        recent_scores = [s for _, s in b["attempt_scores"][-3:]]
        recent_acc = round(sum(recent_scores) / len(recent_scores), 1) if recent_scores else quiz_acc

        total_independent = quiz_total + b["adaptive_independent_total"]
        combined_correct = b["quiz_correct"] + b["adaptive_independent_correct"]
        effective_acc = (
            round((combined_correct / total_independent) * 100.0, 1)
            if total_independent > 0
            else None
        )

        indep_outcomes = list(b["independent_outcomes"].values())
        indep_count = len(indep_outcomes)
        indep_correct = sum(1 for _, ok in indep_outcomes if ok)
        indep_acc = round((indep_correct / indep_count) * 100.0, 1) if indep_count > 0 else effective_acc
        repeated_exposures = max(0, total_independent - indep_count)
        total_attempts = total_independent + b["adaptive_retry_total"] + b["retry_total"]
        trajectory = detect_learning_trajectory(indep_outcomes)

        # Single authoritative mastery status from weakness_engine.py
        mastery_acc = indep_acc if indep_count > 0 else (effective_acc or 0.0)
        mastery = classify_mastery_status(
            mastery_acc,
            total_independent,
            distinct_questions=indep_count if indep_count > 0 else (0 if quiz_total > 0 and len(b["distinct_question_ids"]) == 0 else None),
        )
        # Cap mastery at developing if student succeeds on theory (easy/medium) but fails hard application
        hard_ok, hard_tot = b["by_difficulty"]["hard"]
        if mastery == "strong" and hard_tot >= 2 and (hard_ok / hard_tot) * 100.0 < 50.0:
            mastery = "developing"

        days_since = (
            max(0, (now - b["last_independent_at"]).days)
            if b["last_independent_at"] is not None
            else None
        )
        days_since_rev = (
            max(0, (now - b["last_revision_at"]).days)
            if b["last_revision_at"] is not None
            else None
        )
        has_recent_retention = bool(
            b["revision_success_count"] > 0
            and days_since_rev is not None
            and days_since_rev <= STALE_DAYS_THRESHOLD
        )
        if total_independent == 0:
            evidence_status = "no_evidence"
        elif days_since is not None and days_since > STALE_DAYS_THRESHOLD and not has_recent_retention:
            evidence_status = "stale_evidence"
        elif indep_count < MIN_QUESTIONS_FOR_STRONG:
            evidence_status = "insufficient_evidence"
        else:
            evidence_status = "reliable_evidence"

        # Normalized [0, 1] heuristic priority components
        confidence_scale = min(1.0, max(indep_count, 1) / float(MIN_QUESTIONS_FOR_STRONG)) if total_independent > 0 else 0.0
        weakness_comp = (
            ((100.0 - (mastery_acc or 0.0)) / 100.0) * confidence_scale
            if total_independent > 0
            else 0.0
        )
        repeated_comp = min(
            1.0,
            b["unresolved_repeated_mistakes"] * 0.60 + b["unresolved_mistakes"] * 0.20,
        )
        trend_drop = (
            max(0.0, (quiz_acc - recent_acc) / 100.0)
            if (quiz_acc is not None and recent_acc is not None and len(b["attempt_scores"]) >= 2)
            else 0.0
        )
        if trajectory["status"] == "declining" and trajectory["delta"] is not None:
            trend_drop = max(trend_drop, min(1.0, abs(trajectory["delta"]) / 100.0))
        staleness_comp = (
            min(1.0, days_since / 21.0)
            if (days_since is not None and total_independent > 0 and not has_recent_retention)
            else 0.0
        )
        revision_comp = min(1.0, b["revision_cards_due"] / 2.0)
        exposure_comp = (
            0.85 if total_independent == 0 else (0.45 if indep_count < MIN_QUESTIONS_FOR_STRONG else 0.0)
        )

        priority_score = round(
            min(
                1.0,
                PRIORITY_WEIGHTS["weakness"] * weakness_comp
                + PRIORITY_WEIGHTS["repeated_mistakes"] * repeated_comp
                + PRIORITY_WEIGHTS["trend_decline"] * trend_drop
                + PRIORITY_WEIGHTS["staleness"] * staleness_comp
                + PRIORITY_WEIGHTS["revision_due"] * revision_comp
                + PRIORITY_WEIGHTS["diagnostic_exposure"] * exposure_comp,
            ),
            4,
        )

        rec_diff, rec_mode = _recommend_difficulty(
            mastery_status=mastery,
            evidence_status=evidence_status,
            total_independent=total_independent,
            independent_questions=indep_count,
            repeated_exposures=repeated_exposures,
            unresolved_repeated=b["unresolved_repeated_mistakes"],
            unresolved_mistakes=b["unresolved_mistakes"],
            improving_mistakes=b["improving_mistakes"],
            accuracy=mastery_acc if total_independent > 0 else effective_acc,
            trajectory_status=trajectory["status"],
            by_difficulty=b["by_difficulty"],
        )

        # Data-grounded human-readable reasons (proper pluralization, never fabricate stats)
        reasons: list[str] = []
        if b["unresolved_repeated_mistakes"] > 0:
            n = b["unresolved_repeated_mistakes"]
            reasons.append(
                f"Recent mistakes suggest revisiting this topic ({_plural(n, 'repeated unresolved mistake')})."
            )
        elif b["unresolved_mistakes"] > 0:
            n = b["unresolved_mistakes"]
            reasons.append(f"Recent mistakes suggest revisiting this topic ({_plural(n, 'unresolved mistake')}).")
        if repeated_exposures >= 2 and indep_count < MIN_QUESTIONS_FOR_STRONG:
            reasons.append(
                "Repeated practice does not establish full mastery; more independent questions needed."
            )
        elif 0 < indep_count < MIN_QUESTIONS_FOR_STRONG and b["unresolved_mistakes"] == 0:
            reasons.append(
                f"More independent questions needed ({indep_count}/{MIN_QUESTIONS_FOR_STRONG} distinct questions attempted)."
            )
        if trajectory["status"] in ("improving", "declining", "inconsistent"):
            reasons.append(trajectory["explanation"])
        if mastery == "weak" and total_independent > 0:
            reasons.append(
                f"Current independent accuracy is {mastery_acc}% across {_plural(indep_count, 'independent question')}."
            )
        elif total_independent == 0:
            reasons.append("This topic has not been attempted yet.")
        elif evidence_status == "stale_evidence" and days_since is not None:
            reasons.append(f"Previously strong topic due for revision ({_plural(days_since, 'day')} since last independent practice).")
        elif b["improving_mistakes"] > 0:
            reasons.append("Recently improved via Mistake Notebook retry. Try a new question on this concept.")
        elif b["resolved_mistakes"] > 0 and mastery == "strong":
            reasons.append("You resolved a mistake. Try a different application question.")
        if b["revision_cards_due"] > 0:
            reasons.append(f"{_plural(b['revision_cards_due'], 'Smart Revision card')} due today.")
        if not reasons:
            reasons.append(
                f"Strong independent accuracy ({mastery_acc}% across {_plural(indep_count, 'independent question')})."
            )

        diff_acc = {
            lvl: (round((ok / tot) * 100.0, 1) if tot > 0 else None)
            for lvl, (ok, tot) in b["by_difficulty"].items()
        }

        profiles.append(
            {
                "subject_id": b["subject_id"],
                "subject_name": b["subject_name"],
                "canonical_topic": b["canonical_topic"],
                "mastery_status": mastery,
                "evidence_status": evidence_status,
                "priority_score": priority_score,
                "recommended_difficulty": rec_diff,
                "recommended_mode": rec_mode,
                "reasons": reasons,
                "primary_reason": reasons[0],
                "quiz_total": quiz_total,
                "quiz_correct": b["quiz_correct"],
                "quiz_incorrect": b["quiz_incorrect"],
                "quiz_skipped": b["quiz_skipped"],
                "quiz_accuracy": quiz_acc,
                "recent_accuracy": recent_acc,
                "accuracy_by_difficulty": diff_acc,
                "distinct_questions": len(b["distinct_question_ids"]),
                "total_attempts": total_attempts,
                "independent_questions": indep_count,
                "repeated_exposures": repeated_exposures,
                "independent_accuracy": indep_acc if indep_count > 0 else None,
                "learning_objectives_count": len(b["learning_objectives"]),
                "learning_trajectory": trajectory["status"],
                "trajectory_detail": trajectory,
                "has_recent_retention": has_recent_retention,
                "adaptive_independent_total": b["adaptive_independent_total"],
                "adaptive_independent_correct": b["adaptive_independent_correct"],
                "unresolved_mistakes": b["unresolved_mistakes"],
                "improving_mistakes": b["improving_mistakes"],
                "resolved_mistakes": b["resolved_mistakes"],
                "repeated_mistakes": b["repeated_mistakes"],
                "retry_total": b["retry_total"],
                "retry_correct": b["retry_correct"],
                "last_independent_at": (
                    b["last_independent_at"].isoformat() if b["last_independent_at"] else None
                ),
                "days_since_independent": days_since,
                "last_revision_at": (
                    b["last_revision_at"].isoformat() if b["last_revision_at"] else None
                ),
                "revision_cards_total": b["revision_cards_total"],
                "revision_cards_due": b["revision_cards_due"],
                "syllabus_coverage": b["syllabus_coverage"],
                "available_bank_questions": b["available_bank_questions"],
                "available_evidence_pages": doc_page_counts.get(b["subject_id"], 0),
                "has_uploaded_notes": doc_page_counts.get(b["subject_id"], 0) > 0,
                "priority_breakdown": {
                    "weakness": round(weakness_comp, 3),
                    "repeated_mistakes": round(repeated_comp, 3),
                    "trend_decline": round(trend_drop, 3),
                    "staleness": round(staleness_comp, 3),
                    "revision_due": round(revision_comp, 3),
                    "diagnostic_exposure": round(exposure_comp, 3),
                },
            }
        )

    profiles.sort(key=lambda p: (-p["priority_score"], p["subject_name"], p["canonical_topic"]))
    return {
        "profiles": profiles,
        "weights": PRIORITY_WEIGHTS,
        "stale_days_threshold": STALE_DAYS_THRESHOLD,
    }


def _selection_group_for_profile(profile: dict[str, Any]) -> str:
    if profile["unresolved_mistakes"] > 0 and profile["repeated_mistakes"] > 0:
        return "repeated_mistake"
    if profile["mastery_status"] == "weak":
        return "weak_concept"
    if profile["improving_mistakes"] > 0:
        return "improving_concept"
    if profile["evidence_status"] == "stale_evidence":
        return "retention_check"
    if profile["mastery_status"] == "untested":
        return "untested_diagnostic"
    if profile["resolved_mistakes"] > 0:
        return "resolved_check"
    return "weak_concept"


def _shuffle_question_options(options: list[str], correct_index: int) -> tuple[list[str], int]:
    indexed = [(i, str(o)) for i, o in enumerate(options)]
    rng = random.SystemRandom()
    rng.shuffle(indexed)
    new_opts = [t for _, t in indexed]
    new_correct = next(slot for slot, (orig, _) in enumerate(indexed) if orig == correct_index)
    return new_opts, new_correct


def compose_adaptive_session_plan(
    user_id: int,
    *,
    subject_id: int | None = None,
    requested_count: int = 10,
    focus_topic: str | None = None,
    difficulty_override: str | None = None,
    allow_generate: bool = False,
) -> dict[str, Any]:
    """Compose a deduplicated, evidence-grounded adaptive practice session plan.

    Sources (in priority order):
    1. Validated manual question bank (preferring unseen concept-transfer & related-topic items).
    2. Automatic offline PDF-grounded MCQ generation via quiz_generator.generate_grounded_mcqs()
       when allow_generate=True and explanatory lecture notes are available.
    3. Clearly labeled standard retries of past mistakes (only when short on new questions).
    """
    bounded_count = max(1, min(MAX_SESSION_SIZE, int(requested_count or 10)))
    profile_data = build_topic_learning_profiles(user_id, subject_id=subject_id)
    profiles = profile_data["profiles"]

    if focus_topic and focus_topic.strip():
        ft_clean = focus_topic.strip()
        ft = ft_clean.lower()
        filtered = [p for p in profiles if ft in p["canonical_topic"].lower()]
        if filtered:
            profiles = filtered
        elif subject_id is not None:
            # Notes-only student specifying a focus topic without prior syllabus analysis
            subj_obj = db.session.get(Subject, subject_id)
            if subj_obj and subj_obj.user_id == user_id:
                profiles = [
                    {
                        "subject_id": subj_obj.id,
                        "subject_name": subj_obj.name,
                        "canonical_topic": ft_clean,
                        "mastery_status": "untested",
                        "evidence_status": "no_evidence",
                        "priority_score": 0.068,
                        "recommended_difficulty": difficulty_override or "easy",
                        "recommended_mode": "diagnostic",
                        "primary_reason": "This topic has not been attempted yet.",
                        "available_bank_questions": 0,
                        "has_uploaded_notes": True,
                    }
                ]

    subj_ids = sorted({p["subject_id"] for p in profiles})
    bank_questions = (
        QuizQuestionBank.query.filter(
            QuizQuestionBank.user_id == user_id,
            QuizQuestionBank.subject_id.in_(subj_ids),
        ).all()
        if subj_ids
        else []
    )
    mistakes = (
        MistakeRecord.query.filter(
            MistakeRecord.user_id == user_id,
            MistakeRecord.subject_id.in_(subj_ids),
        ).all()
        if subj_ids
        else []
    )
    mistake_data_by_topic: dict[tuple[int, str], list[tuple[str, str, str]]] = {}
    for m in mistakes:
        mistake_data_by_topic.setdefault((m.subject_id, m.canonical_topic), []).append(
            (m.fingerprint, m.question_text, m.correct_answer_text or "")
        )

    canon_by_subj: dict[int, list[str]] = {}
    for p in profiles:
        canon_by_subj.setdefault(p["subject_id"], []).append(p["canonical_topic"])
    q_by_key: dict[tuple[int, str], list[QuizQuestionBank]] = {}
    for q in bank_rows_valid(bank_questions):
        cname = _match_canonical_topic(q.topic_name, canon_by_subj.get(q.subject_id, []))
        q_by_key.setdefault((q.subject_id, cname), []).append(q)

    selected_items: list[dict[str, Any]] = []
    used_fps: set[str] = set()
    used_q_ids: set[int] = set()
    generated_count = 0
    rejected_count = 0
    bank_selected = 0

    def pick_from_bank(p: dict[str, Any], allow_identical_retry: bool) -> dict[str, Any] | None:
        key = (p["subject_id"], p["canonical_topic"])
        candidates = list(q_by_key.get(key, []))
        target_diff = difficulty_override or p["recommended_difficulty"]
        past_mistakes = mistake_data_by_topic.get(key, [])

        def rank_cand(q: QuizQuestionBank) -> tuple[int, int]:
            c_txt = str(q.options[q.correct_index])
            fp = compute_question_fingerprint(
                subject_id=q.subject_id,
                canonical_topic=p["canonical_topic"],
                question_text=q.question_text,
                correct_answer_text=c_txt,
            )
            cls, _is_t, _is_r = classify_practice_relation(
                q.question_text,
                c_txt,
                fp,
                past_mistakes,
                is_untested=(p["mastery_status"] == "untested"),
                is_stale_strong=(p["evidence_status"] == "stale_evidence" and p["mastery_status"] == "strong"),
            )
            rel_rank = {"concept_transfer": 0, "related_topic": 1, "diagnostic": 1, "retention": 1, "exact_retry": 2}.get(cls, 1)
            diff_rank = 0 if (q.difficulty or "medium").lower() == target_diff else 1
            return (rel_rank, diff_rank)

        candidates.sort(key=rank_cand)

        for q in candidates:
            if q.id in used_q_ids:
                continue
            c_txt = str(q.options[q.correct_index])
            fp = compute_question_fingerprint(
                subject_id=q.subject_id,
                canonical_topic=p["canonical_topic"],
                question_text=q.question_text,
                correct_answer_text=c_txt,
            )
            if fp in used_fps:
                continue
            cls, is_transfer, is_retry = classify_practice_relation(
                q.question_text,
                c_txt,
                fp,
                past_mistakes,
                is_untested=(p["mastery_status"] == "untested"),
                is_stale_strong=(p["evidence_status"] == "stale_evidence" and p["mastery_status"] == "strong"),
            )
            if is_retry and not allow_identical_retry:
                continue

            opts, c_idx = _shuffle_question_options(list(q.options), int(q.correct_index))
            used_fps.add(fp)
            used_q_ids.add(q.id)

            src_ref = dict(q.source_reference) if isinstance(q.source_reference, dict) else {}
            src_ref.setdefault("origin", "manual_bank")
            src_ref["classification"] = cls

            label_prefix = {
                "exact_retry": "Standard retry (no alternative question available yet).",
                "concept_transfer": f"Concept transfer check — {p['primary_reason']}",
                "related_topic": f"Related topic practice — {p['primary_reason']}",
                "diagnostic": f"Diagnostic check — {p['primary_reason']}",
                "retention": f"Retention check — {p['primary_reason']}",
            }.get(cls, p["primary_reason"])

            return {
                "subject_id": q.subject_id,
                "subject_name": p["subject_name"],
                "canonical_topic": p["canonical_topic"],
                "source_question_id": q.id,
                "question_text": q.question_text,
                "options": opts,
                "correct_index": c_idx,
                "explanation": q.explanation or "",
                "source_reference": src_ref,
                "difficulty": target_diff if not is_retry else (q.difficulty or target_diff),
                "selection_reason": label_prefix,
                "selection_group": cls,
                "is_concept_transfer": is_transfer,
                "is_identical_retry": is_retry,
                "fingerprint": fp,
            }
        return None

    # Pass 1: Prefer unseen bank questions across diverse topics (concept transfer first)
    for _pass in range(bounded_count):
        added = False
        for p in profiles:
            if len(selected_items) >= bounded_count:
                break
            picked = pick_from_bank(p, allow_identical_retry=False)
            if picked:
                selected_items.append(picked)
                bank_selected += 1
                added = True
        if not added or len(selected_items) >= bounded_count:
            break

    # Pass 2: Automatic offline PDF-grounded question generation (ZERO manual bank required!)
    pdf_pages_by_subj: dict[int, list[dict[str, object]]] = {}
    if allow_generate and len(selected_items) < bounded_count and subj_ids:
        pdf_pages_by_subj = _load_subject_document_pages(user_id, subj_ids)
        for p in profiles:
            if len(selected_items) >= bounded_count:
                break
            pages = pdf_pages_by_subj.get(p["subject_id"], [])
            if not pages:
                continue
            needed = min(4, bounded_count - len(selected_items))
            target_diff = difficulty_override or p["recommended_difficulty"]
            past_mistakes = mistake_data_by_topic.get((p["subject_id"], p["canonical_topic"]), [])
            try:
                raw_mcqs = generate_grounded_mcqs(
                    topic_name=p["canonical_topic"],
                    difficulty=target_diff,
                    count=needed,
                    document_pages=pages,
                )
            except Exception:
                raw_mcqs = []

            for raw in raw_mcqs:
                if len(selected_items) >= bounded_count:
                    break
                if validate_mcq_payload(raw):
                    rejected_count += 1
                    continue
                opts_raw = list(raw.get("options") or [])
                c_raw = int(raw.get("correct_index", -1))
                if not (0 <= c_raw < len(opts_raw)):
                    rejected_count += 1
                    continue
                c_txt = str(opts_raw[c_raw])
                fp = compute_question_fingerprint(
                    subject_id=p["subject_id"],
                    canonical_topic=p["canonical_topic"],
                    question_text=str(raw.get("question_text") or ""),
                    correct_answer_text=c_txt,
                )
                if fp in used_fps:
                    rejected_count += 1
                    continue
                cls, is_transfer, is_retry = classify_practice_relation(
                    str(raw.get("question_text") or ""),
                    c_txt,
                    fp,
                    past_mistakes,
                    is_untested=(p["mastery_status"] == "untested"),
                    is_stale_strong=(p["evidence_status"] == "stale_evidence" and p["mastery_status"] == "strong"),
                )
                opts, c_idx = _shuffle_question_options(opts_raw, c_raw)
                used_fps.add(fp)
                src_ref = dict(raw.get("source_reference") or {})
                src_ref["origin"] = "grounded_pdf"
                src_ref["classification"] = cls
                selected_items.append(
                    {
                        "subject_id": p["subject_id"],
                        "subject_name": p["subject_name"],
                        "canonical_topic": p["canonical_topic"],
                        "source_question_id": None,
                        "question_text": str(raw["question_text"]),
                        "options": opts,
                        "correct_index": c_idx,
                        "explanation": str(raw.get("explanation") or ""),
                        "source_reference": src_ref,
                        "difficulty": target_diff,
                        "selection_reason": (
                            f"Auto-generated from uploaded notes ({cls.replace('_', ' ')}) — {p['primary_reason']}"
                        ),
                        "selection_group": cls,
                        "is_concept_transfer": is_transfer,
                        "is_identical_retry": is_retry,
                        "fingerprint": fp,
                    }
                )
                generated_count += 1

    # Pass 3: Only if still short, allow clearly-labeled standard retries of past mistakes
    if len(selected_items) < bounded_count:
        for _pass in range(bounded_count - len(selected_items)):
            added = False
            for p in profiles:
                if len(selected_items) >= bounded_count:
                    break
                picked = pick_from_bank(p, allow_identical_retry=True)
                if picked:
                    selected_items.append(picked)
                    bank_selected += 1
                    added = True
            if not added:
                break

    actual_count = len(selected_items)
    pdf_notes_available = any(p.get("has_uploaded_notes") for p in profiles)
    shortfall_msg = None
    if actual_count < bounded_count:
        if actual_count == 0 and not pdf_notes_available:
            shortfall_msg = (
                "No validated questions or explanatory lecture notes are available yet. "
                "Upload lecture notes PDFs in Study Materials or add questions in Practice & Quizzes."
            )
        elif actual_count == 0:
            shortfall_msg = (
                "Uploaded materials did not contain enough topic-relevant explanatory evidence "
                "to generate validated questions safely."
            )
        else:
            shortfall_msg = (
                f"{_plural(actual_count, 'source-grounded question')} available out of {bounded_count} requested. "
                "Upload more explanatory notes or add bank questions to unlock larger sessions."
            )

    return {
        "requested_count": bounded_count,
        "actual_count": actual_count,
        "bank_selected": bank_selected,
        "generated_count": generated_count,
        "rejected_count": rejected_count,
        "pdf_notes_available": pdf_notes_available,
        "recommended_difficulty": (
            difficulty_override
            or (profiles[0]["recommended_difficulty"] if profiles else "easy")
        ),
        "recommended_topics": [
            {
                "subject_id": p["subject_id"],
                "subject_name": p["subject_name"],
                "canonical_topic": p["canonical_topic"],
                "priority_score": p["priority_score"],
                "recommended_difficulty": p["recommended_difficulty"],
                "recommended_mode": p["recommended_mode"],
                "primary_reason": p["primary_reason"],
            }
            for p in profiles[:5]
        ],
        "items": selected_items,
        "insufficient_evidence": actual_count < bounded_count,
        "message": shortfall_msg,
    }


def bank_rows_valid(questions: list[QuizQuestionBank]) -> list[QuizQuestionBank]:
    """Filter question-bank entries to structurally valid 4-option MCQs."""
    out: list[QuizQuestionBank] = []
    for q in questions:
        opts = list(q.options or [])
        if len(opts) < 2 or not (0 <= int(q.correct_index) < len(opts)):
            continue
        if len({str(o).strip().lower() for o in opts}) < len(opts):
            continue
        if not (q.question_text or "").strip():
            continue
        out.append(q)
    return out


def create_adaptive_session(
    user_id: int,
    *,
    subject_id: int | None = None,
    requested_count: int = 10,
    focus_topic: str | None = None,
    difficulty_override: str | None = None,
) -> AdaptiveSession:
    """Persist a new AdaptiveSession with bank + automatically generated PDF-grounded items."""
    if difficulty_override and difficulty_override not in ADAPTIVE_DIFFICULTIES:
        raise ValueError("difficulty must be easy, medium, or hard.")

    plan = compose_adaptive_session_plan(
        user_id,
        subject_id=subject_id,
        requested_count=requested_count,
        focus_topic=focus_topic,
        difficulty_override=difficulty_override,
        allow_generate=True,
    )
    if plan["actual_count"] == 0:
        raise ValueError(
            plan["message"]
            or "No validated questions could be generated from your current study materials."
        )

    session = AdaptiveSession(
        user_id=user_id,
        subject_id=subject_id,
        focus_topic=(focus_topic or "").strip() or None,
        requested_count=plan["requested_count"],
        actual_count=plan["actual_count"],
        selected_difficulty=difficulty_override or plan["recommended_difficulty"],
        status="in_progress",
        correct_count=0,
        answered_count=0,
        newly_recorded_mistakes=0,
        score_percent=0.0,
        topic_breakdown=[],
        created_at=_now_utc(),
    )
    db.session.add(session)
    db.session.flush()

    for idx, item in enumerate(plan["items"]):
        db.session.add(
            AdaptiveSessionItem(
                session_id=session.id,
                order_index=idx,
                subject_id=item["subject_id"],
                canonical_topic=item["canonical_topic"],
                source_question_id=item["source_question_id"],
                question_text=item["question_text"],
                options=item["options"],
                correct_index=item["correct_index"],
                explanation=item["explanation"],
                source_reference=item["source_reference"],
                difficulty=item["difficulty"],
                selection_reason=item["selection_reason"],
                selection_group=item["selection_group"],
                is_concept_transfer=item["is_concept_transfer"],
                is_identical_retry=item["is_identical_retry"],
                fingerprint=item["fingerprint"],
            )
        )
    db.session.flush()
    return session


def _record_adaptive_mistake(user_id: int, item: AdaptiveSessionItem, selected_index: int, now: datetime) -> bool:
    """Save an incorrect adaptive answer into MistakeRecord/MistakeOccurrence safely.

    Returns True if a NEW MistakeRecord was created.
    """
    options = list(item.options or [])
    correct_text = str(options[item.correct_index]) if 0 <= item.correct_index < len(options) else ""
    selected_text = str(options[selected_index]) if 0 <= selected_index < len(options) else None
    fp = item.fingerprint or compute_question_fingerprint(
        subject_id=item.subject_id,
        canonical_topic=item.canonical_topic,
        question_text=item.question_text,
        correct_answer_text=correct_text,
    )

    rec = (
        MistakeRecord.query.filter_by(user_id=user_id, subject_id=item.subject_id, fingerprint=fp)
        .populate_existing()
        .with_for_update()
        .first()
    )
    is_new = False
    if rec is None:
        try:
            with db.session.begin_nested():
                rec = MistakeRecord(
                    user_id=user_id,
                    subject_id=item.subject_id,
                    canonical_topic=item.canonical_topic,
                    fingerprint=fp,
                    original_question_id=item.source_question_id,
                    question_text=item.question_text,
                    options=options,
                    correct_index=item.correct_index,
                    correct_answer_text=correct_text,
                    explanation=item.explanation or "",
                    source_reference=item.source_reference,
                    last_selected_index=selected_index,
                    last_selected_text=selected_text,
                    mistake_count=1,
                    retry_count=0,
                    successful_retry_count=0,
                    consecutive_correct_retries=0,
                    status="unresolved",
                    first_incorrect_at=now,
                    last_incorrect_at=now,
                    created_at=now,
                    updated_at=now,
                )
                db.session.add(rec)
                db.session.flush()
                is_new = True
        except IntegrityError:
            rec = (
                MistakeRecord.query.filter_by(user_id=user_id, subject_id=item.subject_id, fingerprint=fp)
                .populate_existing()
                .with_for_update()
                .first()
            )
            is_new = False

    if rec is None:
        return False

    if not is_new:
        rec.mistake_count += 1
        rec.last_selected_index = selected_index
        rec.last_selected_text = selected_text
        rec.last_incorrect_at = now
        rec.status = "unresolved"
        rec.consecutive_correct_retries = 0
        rec.resolved_at = None
        rec.updated_at = now

    db.session.add(
        MistakeOccurrence(
            mistake_id=rec.id,
            user_id=user_id,
            quiz_question_id=item.source_question_id,
            retry_session_id=f"adaptive:{item.session_id}:{item.id}",
            selected_index=selected_index,
            selected_text=selected_text,
            is_correct=False,
            occurrence_type="quiz_incorrect",
            created_at=now,
        )
    )
    db.session.flush()
    return is_new


def _recompute_session_totals(session: AdaptiveSession, now: datetime) -> None:
    items = (
        AdaptiveSessionItem.query.filter_by(session_id=session.id)
        .order_by(AdaptiveSessionItem.order_index.asc())
        .all()
    )
    answered = [i for i in items if i.submitted_at is not None]
    correct = sum(1 for i in answered if i.is_correct is True)
    session.answered_count = len(answered)
    session.correct_count = correct
    session.score_percent = round((correct / len(items)) * 100.0, 1) if items else 0.0

    breakdown_map: dict[tuple[int, str], dict[str, Any]] = {}
    for i in answered:
        key = (i.subject_id, i.canonical_topic)
        b = breakdown_map.setdefault(
            key,
            {
                "subject_id": i.subject_id,
                "subject_name": i.subject.name if i.subject else None,
                "canonical_topic": i.canonical_topic,
                "answered": 0,
                "correct": 0,
                "concept_transfer_count": 0,
            },
        )
        b["answered"] += 1
        if i.is_correct:
            b["correct"] += 1
        if i.is_concept_transfer:
            b["concept_transfer_count"] += 1

    session.topic_breakdown = [
        {
            **b,
            "accuracy_percent": round((b["correct"] / b["answered"]) * 100.0, 1) if b["answered"] else 0.0,
        }
        for b in breakdown_map.values()
    ]

    if items and len(answered) == len(items) and session.status == "in_progress":
        session.status = "completed"
        session.completed_at = now


def submit_adaptive_answer(
    *,
    user_id: int,
    session_id: str,
    item_id: int,
    selected_index: int,
) -> dict[str, Any]:
    """Grade one adaptive session item safely under row-level locking."""
    session = (
        AdaptiveSession.query.filter_by(id=session_id, user_id=user_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if session is None:
        raise LookupError("Adaptive session not found.")
    if session.status == "abandoned":
        raise ValueError("Cannot submit answers to an abandoned session.")

    item = (
        AdaptiveSessionItem.query.filter_by(id=item_id, session_id=session.id)
        .populate_existing()
        .with_for_update()
        .first()
    )
    if item is None:
        raise LookupError("Question item not found in this session.")
    if item.submitted_at is not None:
        raise AdaptiveItemAlreadySubmittedError("This question has already been answered.")

    options = list(item.options or [])
    if not (0 <= selected_index < len(options)):
        raise ValueError("selected_index is out of range for this question.")

    now = _now_utc()
    is_correct = int(selected_index) == int(item.correct_index)
    item.selected_index = int(selected_index)
    item.is_correct = is_correct
    item.submitted_at = now

    saved_mistake = False
    if not is_correct:
        saved_mistake = _record_adaptive_mistake(user_id, item, selected_index, now)
        if saved_mistake:
            session.newly_recorded_mistakes += 1

    _recompute_session_totals(session, now)
    db.session.flush()
    return {
        "item": item.to_dict(),
        "saved_to_mistake_notebook": not is_correct,
        "new_mistake_created": saved_mistake,
        "session": session.to_summary_dict(),
    }


def get_adaptive_dashboard_summary(user_id: int) -> dict[str, Any]:
    """Compact summary for Dashboard overview card."""
    active = (
        AdaptiveSession.query.filter_by(user_id=user_id, status="in_progress")
        .order_by(AdaptiveSession.created_at.desc())
        .first()
    )
    prof_data = build_topic_learning_profiles(user_id)
    top = prof_data["profiles"][:3]
    return {
        "has_active_session": active is not None,
        "active_session": active.to_summary_dict() if active else None,
        "recommended_topics": [
            {
                "subject_id": p["subject_id"],
                "subject_name": p["subject_name"],
                "canonical_topic": p["canonical_topic"],
                "mastery_status": p["mastery_status"],
                "recommended_difficulty": p["recommended_difficulty"],
                "recommended_mode": p["recommended_mode"],
                "primary_reason": p["primary_reason"],
                "priority_score": p["priority_score"],
            }
            for p in top
        ],
        "has_available_questions": any(
            p["available_bank_questions"] > 0 or p.get("has_uploaded_notes")
            for p in prof_data["profiles"]
        ),
    }
