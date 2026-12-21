"""Permanent Phase 8D.2 regression tests for offline MCQ quality & heading context."""

from __future__ import annotations

from app.services.evidence_selector import select_explanatory_evidence
from app.services.quiz_generator import (
    _extract_display_terms,
    _GENERIC_CLOZE_WORDS,
    generate_grounded_mcqs,
    is_junk_distractor,
)

FORBIDDEN_OPTIONS = {
    "against", "through", "between", "before", "after", "during",
    "each", "separately", "frequently", "provides", "exactly",
    "remaining", "various", "respectively", "processe", "spontaneou", "cycl",
}


def test_prepositions_and_truncated_stems_rejected():
    for bad in ("against", "through", "between", "separately", "frequently", "provides"):
        assert bad in _GENERIC_CLOZE_WORDS
        assert is_junk_distractor(bad) is True

    display = _extract_display_terms(
        "The Carnot cycle consists of reversible isothermal processes and spontaneous entropy changes."
    )
    assert "cycle" in display
    assert "isothermal" in display
    assert "spontaneous" in display
    assert "entropy" in display
    assert "processe" not in display
    assert "spontaneou" not in display
    assert "cycl" not in display


def test_heading_based_context_and_adjacent_topic_isolation():
    pages = [
        {
            "document_id": 10,
            "document_title": "Mixed DBMS Notes",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Normalization:\n"
                "First normal form requires every attribute value in a relational table to be atomic and indivisible.\n"
                "Second normal form eliminates partial functional dependencies on composite candidate keys.\n"
                "Third normal form eliminates transitive functional dependencies between non-prime attributes.\n"
                "\n"
                "Deadlocks:\n"
                "Circular wait forms a closed chain of processes each waiting for a resource held by the next.\n"
            ),
        }
    ]
    ev = select_explanatory_evidence("Normalization", pages, max_results=3, max_sentences=4)
    assert len(ev) >= 1
    combined = " ".join(e["excerpt"] for e in ev)
    assert "atomic" in combined.lower()
    assert "circular wait" not in combined.lower()  # adjacent topic MUST NOT bleed!


def test_honest_insufficient_evidence_returns_empty():
    sparse = [
        {
            "document_id": 20,
            "document_title": "Sparse Notes",
            "category": "notes",
            "page_number": 1,
            "text_content": "Short heading only.",
        }
    ]
    assert generate_grounded_mcqs("Quantum Mechanics", "medium", 3, sparse) == []


def test_six_subject_pdf_only_offline_quality_invariants():
    fixtures = [
        ("RAM - Static and Dynamic", "DECA Notes", (
            "RAM - Static and Dynamic:\n"
            "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing.\n"
            "DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles to retain data.\n"
            "Refresh controllers periodically sense and recharge every capacitor row inside dynamic memory chips.\n"
            "SRAM provides faster access latency and higher cost per bit for processor cache memory.\n"
            "DRAM provides higher storage density and lower cost per bit for main system memory.\n"
        )),
        ("Normalization", "DBMS Notes", (
            "Normalization:\n"
            "First normal form requires every attribute value in a relational table to be atomic and indivisible.\n"
            "Second normal form eliminates partial functional dependencies on composite candidate keys.\n"
            "Third normal form eliminates transitive functional dependencies between non-prime attributes.\n"
            "BCNF requires every non-trivial functional dependency determinant to be a superkey of the relation.\n"
        )),
        ("TCP and UDP", "CN Notes", (
            "TCP and UDP:\n"
            "TCP establishes a reliable connection using a three-way handshake before transferring byte streams.\n"
            "UDP provides connectionless datagram delivery without retransmission or ordering guarantees.\n"
            "TCP implements sliding window flow control and congestion avoidance mechanisms.\n"
            "UDP incurs lower header overhead and latency for streaming and DNS queries.\n"
        )),
        ("Binary Search", "DSA Notes", (
            "Binary Search:\n"
            "Binary search requires the input array to be sorted before comparing against the middle element.\n"
            "Each comparison halves the remaining search interval depending on whether the target is smaller or larger.\n"
            "Binary search achieves logarithmic worst-case time complexity on contiguous sorted arrays.\n"
            "Linear search scans elements sequentially and requires no prior sorting order.\n"
        )),
        ("Carnot Cycle and Entropy", "Thermo Notes", (
            "Carnot Cycle and Entropy:\n"
            "The Carnot cycle consists of two reversible isothermal processes and two reversible adiabatic processes.\n"
            "Maximum thermal efficiency of a Carnot engine depends solely on the absolute source and sink temperatures.\n"
            "Entropy measures the dispersal of thermal energy and never decreases in an isolated spontaneous process.\n"
            "Irreversible friction processes generate additional entropy and reduce actual engine efficiency.\n"
        )),
    ]
    for topic, title, body in fixtures:
        qs = generate_grounded_mcqs(
            topic,
            "medium",
            2,
            [{"document_id": 1, "document_title": title, "category": "notes", "page_number": 1, "text_content": body}],
        )
        assert len(qs) >= 1, f"Expected grounded MCQ for {topic}"
        for q in qs:
            opts = [str(o) for o in q["options"]]
            assert len(opts) == 4
            assert len({o.lower() for o in opts}) == 4
            for o in opts:
                assert o.lower() not in FORBIDDEN_OPTIONS, f"Forbidden option {o!r} in {topic}"
