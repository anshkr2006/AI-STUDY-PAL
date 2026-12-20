"""Tests for Phase 6 centralized topic matching."""

from app.services.topic_matcher import (
    deduplicate_topic_list,
    resolve_topic_name,
    suggest_topics,
)

DECA_TOPICS = [
    {"id": 1, "topic_name": "RAM - Static and Dynamic"},
    {"id": 2, "topic_name": "Karnaugh Map (K-map) Simplification"},
    {"id": 3, "topic_name": "Full Adder and Half Adder"},
    {"id": 4, "topic_name": "Moore and Mealy State Machines"},
]


def test_sram_vs_ram_matches_canonical_static_and_dynamic():
    res = resolve_topic_name("sram vs ram", DECA_TOPICS)
    assert res["status"] == "matched"
    assert res["canonical_id"] == 1
    assert res["canonical_name"] == "RAM - Static and Dynamic"
    assert res["confidence"] >= 0.72


def test_unrelated_custom_topic_is_preserved():
    res = resolve_topic_name("B-Tree Indexing in DBMS", DECA_TOPICS)
    assert res["status"] == "custom"
    assert res["canonical_id"] is None
    assert res["needs_confirmation"] is False


def test_kmap_abbreviation_matches():
    res = resolve_topic_name("k-map", DECA_TOPICS)
    assert res["status"] == "matched"
    assert res["canonical_id"] == 2


def test_deduplicate_topic_list_merges_alias_duplicates():
    out = deduplicate_topic_list(
        ["RAM - Static and Dynamic", "sram vs ram", "k-map", "Karnaugh Map (K-map) Simplification", "Custom Topic"],
        canonical_topics=DECA_TOPICS,
    )
    assert out == ["RAM - Static and Dynamic", "Karnaugh Map (K-map) Simplification", "Custom Topic"]


def test_suggest_topics_returns_ranked_matches():
    hits = suggest_topics("dram", DECA_TOPICS)
    assert hits and hits[0]["canonical_name" if "canonical_name" in hits[0] else "topic_name"] == "RAM - Static and Dynamic"
