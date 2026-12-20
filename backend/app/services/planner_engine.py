"""Explainable prerequisite-aware study scheduling algorithm."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Sequence

import networkx as nx

from app.services.topic_matcher import normalize_topic_text


def _priority_label(score: float) -> str:
    if score >= 5.0:
        return "High"
    if score >= 3.0:
        return "Medium"
    return "Low"


def generate_study_schedule(
    start_date: date,
    exam_date: date,
    daily_hours: float,
    topics_metadata: Sequence[dict[str, object]],
    prerequisite_edges: Sequence[dict[str, object]],
    completed_topics: set[str],
    survival_mode: bool = False,
    include_exam_day: bool = False,
) -> tuple[list[dict[str, object]], bool]:
    """Generate a daily study schedule respecting prerequisites and daily_hours.

    Excludes ``exam_date`` from available preparation days by default unless
    ``include_exam_day=True`` is explicitly requested.
    """
    last_prep_day = exam_date if (include_exam_day or exam_date <= start_date) else (exam_date - timedelta(days=1))
    days_remaining = max(0, (last_prep_day - start_date).days + 1)
    effective_survival = survival_mode or (days_remaining <= 7)

    # Filter out already-completed topics and deduplicate normalized names
    candidates = []
    seen_keys: set[tuple[int, str]] = set()
    for t in topics_metadata:
        raw_name = str(t["topic_name"]).strip()
        norm = normalize_topic_text(raw_name)
        if norm in completed_topics or raw_name.lower() in completed_topics:
            continue
        key = (int(t["subject_id"]), norm)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        candidates.append(t)
    if not candidates:
        return [], effective_survival

    # Score each topic with an explainable priority formula
    scored_map: dict[tuple[int, str], dict[str, object]] = {}
    for t in candidates:
        subj_id = int(t["subject_id"])
        name = str(t["topic_name"]).strip()
        gap_status = str(t.get("gap_status") or "untested")
        weakness_status = str(t.get("weakness_status") or "untested")
        pyq_freq = int(t.get("pyq_frequency") or 0)

        score = 1.0
        reasons: list[str] = []

        if weakness_status == "weak":
            score += 3.0
            reasons.append("weak quiz performance")
        elif weakness_status == "developing":
            score += 1.5
            reasons.append("developing accuracy")
        elif weakness_status == "untested":
            score += 1.0
            reasons.append("untested topic")

        if gap_status == "missing":
            score += 2.0
            reasons.append("missing from notes")
        elif gap_status == "partial":
            score += 1.0
            reasons.append("partially covered in notes")

        if pyq_freq > 0:
            score += min(3.0, pyq_freq * 0.75)
            reasons.append(f"appeared {pyq_freq}x in PYQs")

        # Estimate duration in hours
        if effective_survival:
            duration = 1.0 if score >= 4.0 else 0.5
        else:
            duration = 2.0 if (weakness_status == "weak" or gap_status == "missing") else 1.0
        duration = min(duration, daily_hours)

        scored_map[(subj_id, name)] = {
            "subject_id": subj_id,
            "topic_name": name,
            "duration_hours": duration,
            "priority_score": round(score, 2),
            "priority_label": _priority_label(score),
            "priority_reason": (
                ("Survival Mode: " if effective_survival else "")
                + (", ".join(reasons) if reasons else "standard syllabus coverage")
            ),
        }

    return allocate_tasks(start_date, last_prep_day, daily_hours, list(scored_map.values()),
                          prerequisite_edges), effective_survival


def allocate_tasks(start_date, exam_date, daily_hours, tasks, prerequisite_edges,
                   occupied_hours=None):
    """Allocate eligible tasks in prerequisite order; retain blocked tasks without dates."""
    occupied_hours = occupied_hours or {}
    task_map = {(t["subject_id"], t["topic_name"]): t for t in tasks}
    graph = nx.DiGraph()
    graph.add_nodes_from(task_map)
    for edge in prerequisite_edges:
        u = (edge["subject_id"], edge["prerequisite_topic"])
        v = (edge["subject_id"], edge["topic_name"])
        if u in task_map and v in task_map:
            graph.add_edge(u, v)

    ordered = []
    try:
        for key in nx.lexicographical_topological_sort(
            graph, key=lambda k: -task_map[k]["priority_score"]
        ):
            ordered.append(key)
    except nx.NetworkXUnfeasible:
        # Nodes in cycles and their dependents remain unscheduled.
        pass

    scheduled = {}
    result = []
    used_by_day = dict(occupied_hours)
    for key in ordered:
        item = task_map[key]
        duration = item["duration_hours"]
        parents = list(graph.predecessors(key))
        if all(parent in scheduled for parent in parents) and duration <= daily_hours:
            day = max((scheduled[parent] for parent in parents), default=start_date)
            while day <= exam_date and used_by_day.get(day, 0) + duration > daily_hours + 1e-9:
                day += timedelta(days=1)
            if day <= exam_date:
                scheduled[key] = day
                used_by_day[day] = used_by_day.get(day, 0) + duration
        result.append({**item, "scheduled_date": scheduled.get(key),
                       "status": "pending" if key in scheduled else "unscheduled"})
    for key in graph:
        if key not in ordered:
            result.append({**task_map[key], "scheduled_date": None, "status": "unscheduled"})
    return result
