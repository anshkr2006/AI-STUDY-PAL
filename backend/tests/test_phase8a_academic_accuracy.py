"""Phase 8A regression & multi-subject benchmark tests (5 core + 1 held-out)."""

from __future__ import annotations

from app.services.evidence_selector import (
    filter_topic_sentences,
    select_explanatory_evidence,
)
from app.services.quiz_generator import generate_grounded_mcqs, is_junk_distractor
from app.services.sm2 import generate_flashcards_from_pages
from app.services.syllabus_analyzer import analyze_topics_against_notes
from app.services.viva_engine import evaluate_viva_answer, generate_viva_question


def _mixed_deca_pages():
    return [
        {
            "document_id": 1,
            "document_title": "DECA Syllabus",
            "category": "syllabus",
            "page_number": 1,
            "text_content": (
                "Digital Electronics and Computer Architecture Syllabus\n"
                "Unit 1: Number Systems and Boolean Algebra\n"
                "Gray Code Conversion, 4-variable K-Map minimization.\n"
                "Unit 2: Semiconductor Memories\n"
                "RAM - Static and Dynamic, ROM, PROM, EPROM.\n"
                "Unit 3: Combinational Circuits\n"
                "Full Adder, Flip-Flops, Moore and Mealy State Machines."
            ),
        },
        {
            "document_id": 2,
            "document_title": "DECA Lecture Notes",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing. "
                "DRAM stores each bit as electrical charge inside a capacitor that leaks over time and requires periodic refresh cycles. "
                "SRAM is faster and more expensive per bit, making it suitable for CPU cache memory, whereas DRAM is slower and denser for main system memory. "
                "Gray Code Conversion is a reflected binary code where consecutive numbers differ by only one bit, preventing switching glitches in encoders. "
                "A Full Adder adds three input bits A, B, and Cin to compute Sum and Carry outputs. "
                "A 4-variable K-Map groups adjacent minterms in powers of two to minimize boolean expressions."
            ),
        },
        {
            "document_id": 3,
            "document_title": "DECA PYQ 2024",
            "category": "pyq",
            "page_number": 1,
            "text_content": (
                "Q1. Differentiate between SRAM and DRAM with refresh requirement. [6 marks]\n"
                "Q2. Explain Gray Code Conversion with an example. [4 marks]"
            ),
        },
    ]


def test_mixed_page_segmentation_isolates_sram_dram():
    pages = _mixed_deca_pages()
    ev = select_explanatory_evidence("RAM - Static and Dynamic", pages, max_results=3, max_sentences=4)
    assert ev, "Expected explanatory evidence for RAM - Static and Dynamic"
    top = ev[0]
    assert top["document_title"] == "DECA Lecture Notes"
    assert "capacitor" in top["excerpt"].lower() or "sram" in top["excerpt"].lower()
    assert "gray code" not in top["excerpt"].lower()
    assert "full adder" not in top["excerpt"].lower()
    assert "k-map" not in top["excerpt"].lower()


def test_quiz_excludes_syllabus_metadata_and_offtopic_terms():
    pages = _mixed_deca_pages()
    mcqs = generate_grounded_mcqs("Gray Code Conversion", "medium", 3, pages)
    for q in mcqs:
        text_low = q["question_text"].lower()
        assert "syllabus" not in text_low
        assert "eprom" not in text_low
        assert "eprom" not in " ".join(q["options"]).lower()
        assert q["source_reference"]["document_title"] == "DECA Lecture Notes"
        assert not any(is_junk_distractor(o) for o in q["options"])


def test_viva_excludes_irrelevant_missing_tokens_and_ranks_answers():
    pages = _mixed_deca_pages()
    q_data = generate_viva_question("RAM - Static and Dynamic", "medium", 1, pages)
    assert q_data["source_reference"]["document_title"] == "DECA Lecture Notes"
    ref = str(q_data["reference_answer"])
    assert "full adder" not in ref.lower()
    assert "k-map" not in ref.lower()

    correct = evaluate_viva_answer(
        "SRAM uses bistable flip-flop latches without periodic refreshing and is fast for CPU cache, whereas DRAM stores charge in leaking capacitors that require periodic refresh cycles.",
        ref,
        "RAM - Static and Dynamic",
    )
    partial = evaluate_viva_answer(
        "SRAM is faster than DRAM and does not need refresh.",
        ref,
        "RAM - Static and Dynamic",
    )
    wrong = evaluate_viva_answer(
        "DRAM never requires refreshing and SRAM stores magnetic tracks permanently.",
        ref,
        "RAM - Static and Dynamic",
    )
    assert correct["score"] > partial["score"] > wrong["score"]
    assert correct["contradiction_detected"] is False
    assert partial["contradiction_detected"] is False
    assert wrong["contradiction_detected"] is True
    assert "cycl" not in [m.lower() for m in partial["missing_concepts"]]
    for tok in ("4-variable", "ab", "add", "adder", "adjacent"):
        assert tok not in [m.lower() for m in correct["missing_concepts"]]


def test_binary_search_mixed_page_retrieval_is_non_empty():
    txt = (
        "Binary search locates a target in a sorted array by repeatedly halving the search interval in logarithmic time. "
        "A semaphore coordinates concurrent access to shared resources."
    )
    sents = filter_topic_sentences(txt, "Binary Search", max_sentences=3)
    assert len(sents) == 1
    assert "sorted array" in sents[0].lower()
    assert "logarithmic" in sents[0].lower()
    assert "semaphore" not in sents[0].lower()


def test_mcq_never_uses_unrelated_generic_fallback_pool():
    pages = [
        {
            "document_id": 2,
            "document_title": "DECA Lecture Notes",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Gray Code Conversion is a reflected binary code where consecutive numbers differ by only one bit, "
                "preventing switching glitches in encoders."
            ),
        }
    ]
    mcqs = generate_grounded_mcqs("Gray Code Conversion", "medium", 2, pages)
    forbidden = {"concurrency", "normalization", "indexing", "recursion", "memoization", "multiplexing"}
    for q in mcqs:
        opts = {o.lower() for o in q["options"]}
        assert not (opts & forbidden), f"Unrelated fallback distractor found: {opts}"


def test_flashcards_pair_comparative_sram_dram_and_avoid_generic_prompts():
    pages = _mixed_deca_pages()
    cards = generate_flashcards_from_pages("RAM - Static and Dynamic", 3, pages)
    assert cards, "Expected generated flashcards for RAM - Static and Dynamic"
    for c in cards:
        assert "this behavior" not in c["front_prompt"].lower()
        assert "this memory technology" not in c["front_prompt"].lower()
        assert c["source_reference"]["document_title"] == "DECA Lecture Notes"
    comp_cards = [c for c in cards if "compare sram and dram" in c["front_prompt"].lower()]
    if comp_cards:
        back = comp_cards[0]["back_answer"].lower()
        assert "sram" in back and "dram" in back


def test_generalization_across_dbms_os_cn_dsa_and_held_out_thermodynamics():
    subjects = [
        (
            "BCNF",
            "DBMS Notes",
            "BCNF requires every non-trivial functional dependency to have a superkey as its determinant. "
            "Unlike 3NF, BCNF eliminates all redundancy caused by functional dependencies. "
            "DNS translates domain names into IP addresses for internet routing.",
            "dns",
        ),
        (
            "Paging",
            "OS Notes",
            "Paging divides logical memory into fixed-size pages and physical memory into equal frames to eliminate external fragmentation. "
            "Page tables map virtual page numbers to physical frame numbers during address translation. "
            "A stack follows last-in first-out order.",
            "stack",
        ),
        (
            "TCP and UDP",
            "CN Notes",
            "TCP is a connection-oriented protocol that guarantees reliable, ordered delivery using acknowledgments and retransmissions. "
            "UDP is a connectionless protocol with lower overhead suited for real-time streaming where speed matters more than retransmission. "
            "Binary search cuts a sorted array in half at every step.",
            "binary search",
        ),
        (
            "Binary Search",
            "DSA Notes",
            "Binary search locates a target in a sorted array by repeatedly halving the search interval in logarithmic time. "
            "If the target is smaller than the midpoint, the search continues strictly in the left half. "
            "A semaphore coordinates concurrent access to shared resources.",
            "semaphore",
        ),
        # Held-out unfamiliar subject: Thermodynamics
        (
            "Carnot Cycle",
            "Thermodynamics Notes",
            "The Carnot cycle is an idealized reversible thermodynamic cycle consisting of two isothermal and two adiabatic processes. "
            "Carnot efficiency depends only on the absolute temperatures of the hot and cold reservoirs. "
            "SQL indexes speed up database lookups.",
            "sql",
        ),
    ]

    for topic, title, text, forbidden in subjects:
        sents = filter_topic_sentences(text, topic, max_sentences=3)
        assert sents, f"Expected relevant sentences for {topic}"
        joined = " ".join(sents).lower()
        assert forbidden not in joined, f"Off-topic leak '{forbidden}' found for {topic}: {joined}"
        ev_pages = [{"document_id": 1, "document_title": title, "category": "notes", "page_number": 1, "text_content": text}]
        cards = generate_flashcards_from_pages(topic, 2, ev_pages)
        assert cards, f"Expected flashcards for {topic}"
        for c in cards:
            assert forbidden not in c["back_answer"].lower()


def test_weighted_coverage_math_independent_audit():
    # All missing when notes empty
    empty_res = analyze_topics_against_notes([{"unit_name": "U1", "topics": ["T1", "T2"]}], [])
    assert empty_res["overall_coverage"] == 0.0
    assert empty_res["missing_count"] == 2

    # Empty syllabus
    no_topics = analyze_topics_against_notes([{"unit_name": "U1", "topics": []}], [])
    assert no_topics["total_topics"] == 0
    assert no_topics["overall_coverage"] == 0.0

    # Mixed coverage matches exact mean(coverage_score) * 100
    notes = [
        {
            "document_id": 1,
            "document_title": "Notes",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Normalization organizes database relations to reduce redundancy and eliminate update anomalies. "
                "BCNF enforces that every determinant is a candidate superkey."
            ),
        }
    ]
    res = analyze_topics_against_notes(
        [{"unit_name": "U1", "topics": ["Normalization", "BCNF", "Quantum Gravity"]}],
        notes,
    )
    expected = round((sum(t["coverage_score"] for t in res["topics"]) / res["total_topics"]) * 100, 1)
    assert res["overall_coverage"] == expected
    assert "0.50 * semantic_sim + 0.50 * keyword_overlap" in res["scoring_formula"]
