"""Adaptive Weakness Detection & NetworkX Prerequisite Graph Engine."""

from __future__ import annotations

from typing import Sequence

import networkx as nx

from app.services.topic_matcher import resolve_topic_name

MIN_QUESTIONS_FOR_STRONG = 3
WEAK_THRESHOLD = 60.0
STRONG_THRESHOLD = 80.0


def classify_mastery_status(
    accuracy_percent: float,
    total_questions: int,
    *,
    distinct_questions: int | None = None,
) -> str:
    """Single authoritative mastery classification shared by Dashboard and Weakness Detection.

    - total_questions <= 0 (or distinct_questions <= 0): "untested"
    - accuracy < 60.0: "weak"
    - accuracy < 80.0 OR independent/distinct questions < 3: "developing"
    - accuracy >= 80.0 AND independent/distinct questions >= 3: "strong"
    """
    if total_questions <= 0:
        return "untested"
    effective_distinct = total_questions if distinct_questions is None else distinct_questions
    if effective_distinct <= 0:
        return "untested"
    if accuracy_percent < WEAK_THRESHOLD:
        return "weak"
    if accuracy_percent < STRONG_THRESHOLD or effective_distinct < MIN_QUESTIONS_FOR_STRONG:
        return "developing"
    return "strong"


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

    canon_list = [{"id": i, "topic_name": k} for i, k in enumerate(stats.keys())]
    for attempt in sorted(
        submitted_attempts, key=lambda a: str(a.get("submitted_at") or a.get("created_at") or "")
    ):
        t_name = str(attempt.get("topic_name") or "").strip()
        if not t_name:
            continue
        if t_name not in stats and canon_list:
            match = resolve_topic_name(t_name, canon_list)
            if match["status"] in ("exact", "matched") and match["canonical_name"]:
                t_name = str(match["canonical_name"])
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
        total_q = b["total_questions"]
        attempts_n = b["attempts"]
        if attempts_n == 0 or total_q == 0:
            status = "untested"
            accuracy = None
            weighted_accuracy = None
            confidence = "none"
            consistency_score = None
            recommended_difficulty = "easy"
            recommendation_reason = f"Untested topic: no submitted quiz attempts yet for '{t_name}'."
            untested_topics.append(t_name)
        else:
            accuracy = round((b["correct_count"] / total_q) * 100, 1)
            diff_weights = {"easy": 0.90, "medium": 1.00, "hard": 1.15}
            w_sum = 0.0
            w_total = 0.0
            scores_list: list[float] = []
            for idx, h in enumerate(b["history"]):
                sp = float(h.get("score_percent") if h.get("score_percent") is not None else accuracy)
                scores_list.append(sp)
                dw = diff_weights.get(str(h.get("difficulty") or "medium").lower(), 1.0)
                recency_w = 1.0 + 0.25 * idx
                w = dw * recency_w
                w_sum += min(100.0, sp * (1.0 if dw <= 1.0 else 1.05)) * w
                w_total += w
            weighted_accuracy = round(w_sum / w_total, 1) if w_total > 0 else accuracy

            if len(scores_list) >= 2:
                spread = max(scores_list) - min(scores_list)
                consistency_score = round(max(0.0, 1.0 - (spread / 100.0)), 2)
            else:
                consistency_score = None

            if total_q >= 6 and attempts_n >= 2:
                confidence = "high"
            elif total_q >= 3:
                confidence = "medium"
            else:
                confidence = "low"

            effective_acc = weighted_accuracy if weighted_accuracy is not None else accuracy
            status = classify_mastery_status(effective_acc, total_q)
            if status == "weak":
                recommended_difficulty = "easy"
                weak_topics.append(t_name)
                recommendation_reason = (
                    f"Weak performance ({accuracy}% across {total_q} question(s), {confidence} confidence); "
                    f"practice '{t_name}' at 'easy' difficulty."
                )
            elif status == "developing":
                recommended_difficulty = "medium"
                if effective_acc >= STRONG_THRESHOLD and total_q < MIN_QUESTIONS_FOR_STRONG:
                    recommendation_reason = (
                        f"Limited evidence ({accuracy}% on {total_q} question(s)); "
                        f"complete at least {MIN_QUESTIONS_FOR_STRONG} questions before confirming mastery."
                    )
                else:
                    recommendation_reason = (
                        f"Developing ({accuracy}% across {attempts_n} attempt(s), {confidence} confidence); "
                        f"continue at 'medium' difficulty."
                    )
            else:
                recommended_difficulty = "hard"
                recommendation_reason = (
                    f"Consistent mastery ({accuracy}% across {total_q} questions, {attempts_n} attempt(s), "
                    f"{confidence} confidence); ready for 'hard' difficulty."
                )

        prereqs = sorted(graph.predecessors(t_name)) if t_name in graph else []
        topic_profiles.append(
            {
                "topic_name": t_name,
                "status": status,
                "accuracy_percent": accuracy,
                "weighted_accuracy_percent": weighted_accuracy,
                "confidence": confidence,
                "consistency_score": consistency_score,
                "attempts": attempts_n,
                "total_questions": total_q,
                "recommended_difficulty": recommended_difficulty,
                "recommendation_reason": recommendation_reason,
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
