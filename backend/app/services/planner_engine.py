"""Explainable prerequisite-aware study scheduling algorithm."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Sequence

import networkx as nx


def generate_study_schedule(
    start_date: date,
    exam_date: date,
    daily_hours: float,
    topics_metadata: Sequence[dict[str, object]],
    prerequisite_edges: Sequence[dict[str, object]],
    completed_topics: set[str],
    survival_mode: bool = False,
) -> tuple[list[dict[str, object]], bool]:
    """Generate a daily study schedule respecting prerequisites and daily_hours."""
    days_remaining = max(1, (exam_date - start_date).days + 1)
    effective_survival = survival_mode or (days_remaining <= 7)

    # Filter out already-completed topics
    candidates = [
        t
        for t in topics_metadata
        if str(t["topic_name"]).strip().lower() not in completed_topics
    ]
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
            "duration_hours": round(duration, 2),
            "priority_score": round(score, 2),
            "priority_reason": (
                ("Survival Mode: " if effective_survival else "")
                + (", ".join(reasons) if reasons else "standard syllabus coverage")
            ),
        }

    # Build prerequisite DAG per (subject_id, topic_name)
    graph = nx.DiGraph()
    for key in scored_map:
        graph.add_node(key)

    for edge in prerequisite_edges:
        subj_id = int(edge["subject_id"])
        u = (subj_id, str(edge["prerequisite_topic"]).strip())
        v = (subj_id, str(edge["topic_name"]).strip())
        if u in scored_map and v in scored_map and u != v:
            graph.add_edge(u, v)

    # Order topics respecting prerequisites, highest priority first
    try:
        ordered_keys = list(
            nx.lexicographical_topological_sort(
                graph, key=lambda k: -scored_map[k]["priority_score"]
            )
        )
    except nx.NetworkXUnfeasible:
        ordered_keys = sorted(
            scored_map.keys(),
            key=lambda k: -scored_map[k]["priority_score"],
        )

    # In Survival Mode, cap total hours to available capacity before exam
    total_capacity = days_remaining * daily_hours
    scheduled_tasks: list[dict[str, object]] = []

    day_offset = 0
    used_today = 0.0
    used_total = 0.0

    for key in ordered_keys:
        item = scored_map[key]
        dur = item["duration_hours"]

        if effective_survival and (used_total + dur > total_capacity + 0.01):
            break

        while day_offset < days_remaining - 1 and (used_today + dur > daily_hours + 0.01):
            day_offset += 1
            used_today = 0.0

        scheduled_date = start_date + timedelta(days=min(day_offset, days_remaining - 1))
        used_today += dur
        used_total += dur

        scheduled_tasks.append(
            {
                "subject_id": item["subject_id"],
                "topic_name": item["topic_name"],
                "scheduled_date": scheduled_date,
                "duration_hours": dur,
                "priority_score": item["priority_score"],
                "priority_reason": item["priority_reason"],
            }
        )

    return scheduled_tasks, effective_survival
