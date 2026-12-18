"""Syllabus vs Notes Gap Analysis service."""

from __future__ import annotations

from typing import Sequence

from app.services.nlp_service import (
    chunk_document_pages,
    compute_similarity_matrix,
    keyword_overlap_score,
)


def analyze_topics_against_notes(
    units: Sequence[dict[str, object]],
    note_pages: Sequence[dict[str, object]],
) -> dict[str, object]:
    """Compare extracted/edited syllabus topics against note chunks."""
    flat_topics: list[dict[str, object]] = []
    for unit_idx, unit in enumerate(units, start=1):
        unit_name = str(unit.get("unit_name") or f"Unit {unit_idx}").strip()
        unit_order = int(unit.get("unit_order") or unit_idx)
        for raw_topic in unit.get("topics") or []:
            topic_name = str(raw_topic).strip()
            if topic_name:
                flat_topics.append(
                    {
                        "unit_name": unit_name,
                        "unit_order": unit_order,
                        "topic_name": topic_name,
                    }
                )

    if not flat_topics:
        return {
            "topics": [],
            "overall_coverage": 0.0,
            "covered_count": 0,
            "partial_count": 0,
            "missing_count": 0,
            "total_topics": 0,
            "method_used": "none",
        }

    chunks = chunk_document_pages(note_pages)
    if not chunks:
        results = [
            {
                **t,
                "status": "missing",
                "coverage_score": 0.0,
                "matched_references": [],
                "recommendation": (
                    f"No extractable text found in selected notes. Upload readable notes covering '{t['topic_name']}'."
                ),
            }
            for t in flat_topics
        ]
        return {
            "topics": results,
            "overall_coverage": 0.0,
            "covered_count": 0,
            "partial_count": 0,
            "missing_count": len(results),
            "total_topics": len(results),
            "method_used": "keyword",
        }

    queries = [t["topic_name"] for t in flat_topics]
    corpus = [c.text for c in chunks]
    sim_matrix, method_used = compute_similarity_matrix(queries, corpus)

    results: list[dict[str, object]] = []
    covered_count = 0
    partial_count = 0
    missing_count = 0
    total_score = 0.0

    for idx, topic in enumerate(flat_topics):
        topic_name = topic["topic_name"]
        scored_chunks: list[tuple[float, int]] = []
        for c_idx, chunk in enumerate(chunks):
            vec_sim = float(sim_matrix[idx, c_idx])
            kw_sim = keyword_overlap_score(topic_name, chunk.text)
            combined = min(1.0, 0.55 * vec_sim + 0.45 * kw_sim)
            scored_chunks.append((combined, c_idx))

        scored_chunks.sort(key=lambda item: item[0], reverse=True)
        best_score = round(scored_chunks[0][0], 3) if scored_chunks else 0.0
        total_score += best_score

        refs = []
        seen_doc_pages: set[tuple[int, int]] = set()
        for score, c_idx in scored_chunks:
            if score < 0.15 or len(refs) >= 2:
                continue
            chunk = chunks[c_idx]
            key = (chunk.document_id, chunk.page_number)
            if key in seen_doc_pages:
                continue
            seen_doc_pages.add(key)
            excerpt = chunk.text[:220].replace("\n", " ").strip()
            if len(chunk.text) > 220:
                excerpt += "..."
            refs.append(
                {
                    "document_id": chunk.document_id,
                    "document_title": chunk.document_title,
                    "page_number": chunk.page_number,
                    "score": round(score, 3),
                    "excerpt": excerpt,
                }
            )

        if best_score >= 0.45:
            status = "covered"
            covered_count += 1
            ref_label = (
                f"{refs[0]['document_title']} (p. {refs[0]['page_number']})"
                if refs
                else "selected notes"
            )
            recommendation = f"Covered in {ref_label}. Review key definitions and practice problems."
        elif best_score >= 0.20:
            status = "partial"
            partial_count += 1
            ref_hint = (
                f" (see {refs[0]['document_title']}, p. {refs[0]['page_number']})"
                if refs
                else ""
            )
            recommendation = f"Partially covered{ref_hint}. Expand your notes with deeper explanations and worked examples for '{topic_name}'."
        else:
            status = "missing"
            missing_count += 1
            recommendation = f"Not found in selected notes. Study '{topic_name}' from your textbook or upload dedicated lecture notes."

        results.append(
            {
                **topic,
                "status": status,
                "coverage_score": best_score,
                "matched_references": refs,
                "recommendation": recommendation,
            }
        )

    overall_coverage = round((total_score / len(results)) * 100, 1)
    return {
        "topics": results,
        "overall_coverage": overall_coverage,
        "covered_count": covered_count,
        "partial_count": partial_count,
        "missing_count": missing_count,
        "total_topics": len(results),
        "method_used": method_used,
    }
