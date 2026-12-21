"""Unseen-subject regression tests for centralized academic evidence selection.

Covers Digital Electronics, Operating Systems, DBMS, and Computer Networks
across notes-only, PYQs-only, syllabus-only, mixed sources, solved vs unsolved
questions, misleading filenames, paraphrases, contradictions, and flashcards.
"""

import pytest

from app.services.evidence_selector import (
    classify_passage,
    is_usable_answer_sentence,
    select_explanatory_evidence,
)
from app.services.sm2 import generate_flashcards_from_pages
from app.services.viva_engine import evaluate_viva_answer, generate_viva_question


SUBJECT_FIXTURES = [
    {
        "name": "Digital Electronics",
        "topic": "RAM - Static and Dynamic",
        "notes_title": "Lecture Unit 2 Memory",
        "notes": (
            "SRAM uses flip-flop bistable latches to store each bit without requiring periodic refreshing. "
            "Because SRAM retains data rapidly, it is widely used in CPU cache memory despite its higher cost. "
            "DRAM stores each bit as electrical charge inside tiny capacitors that leak over time, "
            "so DRAM requires periodic refreshing every few milliseconds and is denser and cheaper."
        ),
        "pyq_title": "DECA 2023 Paper",
        "pyq": (
            "Exam Year: 2023\n"
            "Q1. Compare Static RAM (SRAM) and Dynamic RAM (DRAM) with applications. (10 Marks)\n"
            "Q2. Convert binary 1011 to Gray code and explain its advantage. (5 Marks)"
        ),
        "solved_pyq": (
            "Q1. Explain SRAM vs DRAM refreshing. (10 Marks)\n"
            "Answer: SRAM stores bits in flip-flop latches without refreshing, whereas DRAM stores charge "
            "in capacitors that leak and therefore require periodic refreshing."
        ),
        "syllabus": (
            "Unit 1: Number Systems and Codes\n"
            "1. Gray Code Conversion\n"
            "Unit 2: Semiconductor Memories\n"
            "1. RAM - Static and Dynamic\n"
            "2. Cache Memory Organization"
        ),
        "correct_paraphrase": (
            "Static RAM holds bits using latch circuits and never needs refresh cycles, making it fast for cache. "
            "Dynamic RAM keeps electrical charge in leaking capacitors, so it must be refreshed regularly."
        ),
        "wrong_answer": (
            "DRAM never requires refreshing and stores bits on magnetic tape reels for permanent storage."
        ),
    },
    {
        "name": "Operating Systems",
        "topic": "Deadlock Avoidance",
        "notes_title": "OS Unit 3 Notes",
        "notes": (
            "Deadlock avoidance ensures a system never enters an unsafe state by checking resource allocation "
            "requests dynamically before granting them. "
            "The Banker's Algorithm evaluates whether a safe sequence exists so every process can finish "
            "without causing circular wait."
        ),
        "pyq_title": "OS Final 2024",
        "pyq": (
            "Exam Year: 2024\n"
            "Q1. Explain deadlock avoidance using the Banker's Algorithm. (10 Marks)\n"
            "Q2. List the four Coffman conditions for deadlock. (5 Marks)"
        ),
        "solved_pyq": (
            "Q1. What is deadlock avoidance? (5 Marks)\n"
            "Solution: Deadlock avoidance checks every resource request dynamically to keep the system in a safe "
            "state where all processes can complete."
        ),
        "syllabus": (
            "Unit 3: Process Synchronization\n"
            "1. Deadlock Prevention\n"
            "2. Deadlock Avoidance\n"
            "3. Banker's Algorithm"
        ),
        "correct_paraphrase": (
            "The operating system avoids deadlock by inspecting each resource request beforehand and verifying "
            "a safe execution sequence exists so processes never reach an unsafe circular wait."
        ),
        "wrong_answer": (
            "Deadlock avoidance always deletes all running processes immediately whenever a disk write starts."
        ),
    },
    {
        "name": "DBMS",
        "topic": "Third Normal Form",
        "notes_title": "DBMS Normalization Guide",
        "notes": (
            "Third Normal Form (3NF) removes transitive functional dependencies so non-prime attributes depend "
            "only on candidate keys. "
            "A relation in 2NF achieves 3NF when every non-key attribute depends directly on the primary key "
            "without passing through another non-key attribute."
        ),
        "pyq_title": "DBMS 2022 Paper",
        "pyq": (
            "Exam Year: 2022\n"
            "Q1. Define Third Normal Form (3NF) and compare it with BCNF. (10 Marks)\n"
            "Q2. Explain transitive dependency with an example. (5 Marks)"
        ),
        "solved_pyq": (
            "Q1. State the rule for 3NF. (5 Marks)\n"
            "Ans: A relation is in Third Normal Form when it is in 2NF and contains no transitive dependencies "
            "from non-prime attributes to candidate keys."
        ),
        "syllabus": (
            "Unit 4: Relational Database Design\n"
            "1. Functional Dependencies\n"
            "2. Second Normal Form\n"
            "3. Third Normal Form"
        ),
        "correct_paraphrase": (
            "In 3NF, tables eliminate transitive dependencies so that non-key columns depend strictly and "
            "directly on the candidate key rather than another non-key column."
        ),
        "wrong_answer": (
            "Third Normal Form allows duplicate transitive tables and never uses primary keys."
        ),
    },
    {
        "name": "Computer Networks",
        "topic": "TCP Three-Way Handshake",
        "notes_title": "CN Transport Layer",
        "notes": (
            "The TCP Three-Way Handshake establishes a reliable connection using SYN, SYN-ACK, and ACK segments. "
            "Both client and server synchronize initial sequence numbers before exchanging application data "
            "to guarantee ordered delivery."
        ),
        "pyq_title": "CN 2023 Exam",
        "pyq": (
            "Exam Year: 2023\n"
            "Q1. Describe the TCP Three-Way Handshake process with a diagram. (10 Marks)\n"
            "Q2. Differentiate between TCP and UDP headers. (5 Marks)"
        ),
        "solved_pyq": (
            "Q1. How does TCP establish a connection? (5 Marks)\n"
            "Answer: TCP establishes a reliable connection through the SYN, SYN-ACK, and ACK handshake to "
            "synchronize sequence numbers on both hosts."
        ),
        "syllabus": (
            "Unit 4: Transport Layer Protocols\n"
            "1. UDP Overview\n"
            "2. TCP Three-Way Handshake\n"
            "3. Congestion Control"
        ),
        "correct_paraphrase": (
            "TCP sets up a reliable link by exchanging SYN, SYN-ACK, and ACK packets so both endpoints align "
            "their starting sequence numbers before sending user data."
        ),
        "wrong_answer": (
            "TCP never performs a handshake and sends unreliable unsequenced datagrams without acknowledgment."
        ),
    },
]


@pytest.mark.parametrize("fx", SUBJECT_FIXTURES, ids=[f["name"] for f in SUBJECT_FIXTURES])
def test_mixed_notes_and_pyqs_always_select_lecture_notes(fx):
    pages = [
        {"document_id": 1, "document_title": fx["pyq_title"], "category": "pyq", "page_number": 1, "text_content": fx["pyq"]},
        {"document_id": 2, "document_title": fx["syllabus"], "category": "syllabus", "page_number": 1, "text_content": fx["syllabus"]},
        {"document_id": 3, "document_title": fx["notes_title"], "category": "notes", "page_number": 2, "text_content": fx["notes"]},
    ]
    q = generate_viva_question(fx["topic"], "medium", 1, pages)
    assert "error" not in q
    assert q["source_reference"]["document_title"] == fx["notes_title"]
    assert q["source_reference"]["page_number"] == 2
    assert q["source_reference"]["evidence_type"] in ("explanatory_notes", "worked_example")

    # Correct paraphrase must beat incorrect/contradictory answer clearly
    good = evaluate_viva_answer(fx["correct_paraphrase"], q["reference_answer"], fx["topic"])
    bad = evaluate_viva_answer(fx["wrong_answer"], q["reference_answer"], fx["topic"])
    assert good["score"] > bad["score"]
    assert good["score"] >= 5.0
    assert bad["score"] <= 4.0

    # Flashcards must cite notes and never place an unanswered question / exam prompt on back
    cards = generate_flashcards_from_pages(fx["topic"], 3, pages)
    assert len(cards) >= 1
    for card in cards:
        assert card["source_reference"]["document_title"] == fx["notes_title"]
        assert is_usable_answer_sentence(card["back_answer"])
        assert not card["back_answer"].strip().endswith("?")
        assert card["front_prompt"].strip().lower() != card["back_answer"].strip().lower()


@pytest.mark.parametrize("fx", SUBJECT_FIXTURES, ids=[f["name"] for f in SUBJECT_FIXTURES])
def test_pyq_only_and_syllabus_only_return_insufficient_evidence(fx):
    pyq_only = [{"document_id": 1, "document_title": fx["pyq_title"], "category": "pyq", "page_number": 1, "text_content": fx["pyq"]}]
    syl_only = [{"document_id": 2, "document_title": "Course Outline", "category": "syllabus", "page_number": 1, "text_content": fx["syllabus"]}]

    assert generate_viva_question(fx["topic"], "medium", 1, pyq_only).get("error")
    assert generate_viva_question(fx["topic"], "medium", 1, syl_only).get("error")
    assert generate_flashcards_from_pages(fx["topic"], 3, pyq_only) == []
    assert generate_flashcards_from_pages(fx["topic"], 3, syl_only) == []


@pytest.mark.parametrize("fx", SUBJECT_FIXTURES, ids=[f["name"] for f in SUBJECT_FIXTURES])
def test_solved_pyq_provides_clean_answer_evidence_when_no_notes(fx):
    pages = [
        {"document_id": 1, "document_title": fx["pyq_title"], "category": "pyq", "page_number": 3, "text_content": fx["solved_pyq"]},
    ]
    ev = select_explanatory_evidence(fx["topic"], pages)
    assert len(ev) >= 1
    assert ev[0]["evidence_type"] == "solved_question"
    assert ev[0]["page_number"] == 3
    assert "marks" not in ev[0]["excerpt"].lower()


@pytest.mark.parametrize("fx", SUBJECT_FIXTURES, ids=[f["name"] for f in SUBJECT_FIXTURES])
def test_misleading_filename_still_classified_by_actual_content(fx):
    # A PYQ falsely titled "Lecture Notes Final" and labeled category="notes" must STILL be rejected!
    misleading_pyq = classify_passage(fx["pyq"], category="notes", document_title="Lecture Notes Final")
    assert misleading_pyq["is_answer_eligible"] is False
    assert misleading_pyq["evidence_type"] == "unsolved_question"

    # Genuine explanatory notes falsely titled "PYQ Archive" with empty category must STILL be accepted!
    misleading_notes = classify_passage(fx["notes"], category="", document_title="PYQ Archive 2024")
    assert misleading_notes["is_answer_eligible"] is True
    assert misleading_notes["evidence_type"] == "explanatory_notes"


def test_sentence_scoped_negation_handles_partial_comparative_excerpt():
    # Reference covers only DRAM (no negation words)
    dram_only_ref = (
        "DRAM stores bits as electrical charge in capacitors that leak over time. "
        "Therefore DRAM requires periodic refreshing every few milliseconds and is denser and cheaper."
    )
    # Valid comparative answer mentioning SRAM "never needs refresh cycles" must NOT falsely contradict DRAM
    valid_answer = (
        "Static RAM holds bits using latch circuits and never needs refresh cycles, making it fast for cache. "
        "Dynamic RAM keeps electrical charge in leaking capacitors, so it must be refreshed regularly."
    )
    # False answer directly contradicting DRAM MUST still be caught
    wrong_answer = (
        "DRAM never requires refreshing and stores bits on magnetic tape reels for permanent storage."
    )
    good = evaluate_viva_answer(valid_answer, dram_only_ref, "RAM - Static and Dynamic")
    bad = evaluate_viva_answer(wrong_answer, dram_only_ref, "RAM - Static and Dynamic")
    assert good["contradiction_detected"] is False
    assert good["score"] >= 5.0
    assert bad["contradiction_detected"] is True
    assert bad["score"] <= 3.5
