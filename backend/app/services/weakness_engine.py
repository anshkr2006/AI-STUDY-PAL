"""Adaptive Weakness Detection & NetworkX Prerequisite Graph Engine."""

from __future__ import annotations

from typing import Sequence

import networkx as nx


def build_prerequisite_graph(edges: Sequence[dict[str, str]]) -> nx.DiGraph:
    """Build a directed graph where edge (prereq -> topic) means prereq is required for topic."""
    graph = nx.DiGraph()
    for edge in edges:
        prereq = str(edge["prerequisite_topic"]).strip()
        topic = str(edge["topic_name"]).strip()
        if prereq and topic and prereq != topic:
            graph.add_edge(prereq, topic)
    return graph


def compute_topic_mastery_and_weaknesses(
    known_topics: Sequence[str],
    submitted_attempts: Sequence[dict[str, object]],
    prerequisite_edges: Sequence[dict[str, str]],
) -> dict[str, object]:
    """Analyze actual quiz attempts to distinguish untested vs weak/developing/strong topics."""
    stats: dict[str, dict[str, object]] = {}

    for topic in known_topics:
        cleaned = str(topic).strip()
        if cleaned:
            stats.setdefault(
                cleaned,
                {
                    "topic_name": cleaned,
                    "attempts": 0,
                    "total_questions": 0,
                    "correct_count": 0,
                    "history": [],
                },
            )

    for attempt in sorted(
        submitted_attempts, key=lambda a: str(a.get("submitted_at") or a.get("created_at") or "")
    ):
        t_name = str(attempt.get("topic_name") or "").strip()
        if not t_name:
            continue
        bucket = stats.setdefault(
            t_name,
            {
                "topic_name": t_name,
                "attempts": 0,
                "total_questions": 0,
                "correct_count": 0,
                "history": [],
            },
        )
        bucket["attempts"] += 1
        bucket["total_questions"] += int(attempt.get("total_questions") or 0)
        bucket["correct_count"] += int(attempt.get("correct_count") or 0)
        bucket["history"].append(
            {
                "attempt_id": attempt.get("id"),
                "score_percent": attempt.get("score_percent"),
                "difficulty": attempt.get("difficulty"),
                "submitted_at": attempt.get("submitted_at"),
            }
        )

    graph = build_prerequisite_graph(prerequisite_edges)
    for node in graph.nodes:
        stats.setdefault(
            node,
            {
                "topic_name": node,
                "attempts": 0,
                "total_questions": 0,
                "correct_count": 0,
                "history": [],
            },
        )

    topic_profiles: list[dict[str, object]] = []
    weak_topics: list[str] = []
    untested_topics: list[str] = []

    for t_name, b in stats.items():
        if b["attempts"] == 0 or b["total_questions"] == 0:
            status = "untested"
            accuracy = None
            recommended_difficulty = "easy"
            untested_topics.append(t_name)
        else:
            accuracy = round((b["correct_count"] / b["total_questions"]) * 100, 1)
            if accuracy < 60.0:
                status = "weak"
                recommended_difficulty = "easy"
                weak_topics.append(t_name)
            elif accuracy < 80.0:
                status = "developing"
                recommended_difficulty = "medium"
            else:
                status = "strong"
                recommended_difficulty = "hard"

        prereqs = sorted(graph.predecessors(t_name)) if t_name in graph else []
        topic_profiles.append(
            {
                "topic_name": t_name,
                "status": status,
                "accuracy_percent": accuracy,
                "attempts": b["attempts"],
                "total_questions": b["total_questions"],
                "recommended_difficulty": recommended_difficulty,
                "prerequisites": prereqs,
                "history": b["history"],
            }
        )

    # Diagnostic prerequisite checks for weak topics using NetworkX ancestors
    diagnostic_recommendations: list[dict[str, object]] = []
    profile_map = {p["topic_name"]: p for p in topic_profiles}

    for weak in weak_topics:
        ancestors = sorted(nx.ancestors(graph, weak)) if weak in graph else []
        flagged_prereqs = [
            {
                "topic_name": anc,
                "status": profile_map[anc]["status"],
                "accuracy_percent": profile_map[anc]["accuracy_percent"],
                "recommended_difficulty": profile_map[anc]["recommended_difficulty"],
            }
            for anc in ancestors
            if profile_map[anc]["status"] in ("weak", "untested")
        ]
        if flagged_prereqs:
            prereq_names = ", ".join(p["topic_name"] for p in flagged_prereqs)
            message = (
                f"You scored below 60% in '{weak}'. Diagnose and strengthen its prerequisite(s) first: {prereq_names}."
            )
        else:
            message = (
                f"'{weak}' is currently weak ({profile_map[weak]['accuracy_percent']}%). Practice '{weak}' at 'easy' difficulty."
            )

        diagnostic_recommendations.append(
            {
                "weak_topic": weak,
                "accuracy_percent": profile_map[weak]["accuracy_percent"],
                "prerequisite_checks": flagged_prereqs,
                "recommendation": message,
            }
        )

    # Topological order for dependency visualization
    try:
        topo_order = list(nx.topological_sort(graph))
    except nx.NetworkXUnfeasible:
        topo_order = sorted(graph.nodes)

    return {
        "topics": sorted(topic_profiles, key=lambda x: (x["status"] != "weak", x["topic_name"])),
        "weak_topics": sorted(weak_topics),
        "untested_topics": sorted(untested_topics),
        "diagnostic_recommendations": diagnostic_recommendations,
        "prerequisite_graph": {
            "nodes": topo_order,
            "edges": [
                {"from": u, "to": v} for u, v in graph.edges()
            ],
        },
    }
