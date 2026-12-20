"""Phase 6.1 regression tests for syllabus extraction, weakness matching, flashcards, and Mentor source labeling."""

from app.services.mentor_service import build_local_extractive_answer
from app.services.nlp_service import extract_syllabus_units_and_topics
from app.services.sm2 import generate_flashcards_from_pages
from app.services.weakness_engine import compute_topic_mastery_and_weaknesses


def test_syllabus_extraction_strips_list_numbers_but_preserves_technical_terms():
    pages = [
        {
            "page_number": 1,
            "text_content": (
                "Unit 1: Combinational Circuits\n"
                "1. Karnaugh Map (K-map) Simplification\n"
                "2. Gray Code Conversion\n"
                "3. Full Adder and 4-bit adder\n"
                "4. Excess-3 and 2's complement arithmetic\n"
                "Unit 2: Architecture & Databases\n"
                "5. 8085 and 8086 Microprocessors\n"
                "6. IPv4, BCNF, 3NF, RAID 5\n"
            ),
        }
    ]
    units = extract_syllabus_units_and_topics(pages)
    all_topics = [t for u in units for t in u["topics"]]
    assert "Gray Code Conversion" in all_topics
    assert not any(t.endswith(" 3") or t.endswith(" 2") for t in all_topics)
    joined = " | ".join(all_topics)
    for term in ("8085", "8086", "Excess-3", "2's complement", "4-bit adder", "BCNF", "IPv4", "3NF", "RAID 5"):
        assert term in joined, f"Missing preserved term: {term}"


def test_weakness_matches_alias_and_scores_0_40_70_100():
    known = ["RAM - Static and Dynamic", "Gray Code Conversion", "BCNF", "RAID 5", "Deadlock"]
    attempts = [
        {"id": 1, "topic_name": "sram vs ram", "total_questions": 2, "correct_count": 0, "score_percent": 0.0, "difficulty": "medium"},
        {"id": 2, "topic_name": "Gray Code Conversion", "total_questions": 5, "correct_count": 2, "score_percent": 40.0, "difficulty": "medium"},
        {"id": 3, "topic_name": "BCNF", "total_questions": 10, "correct_count": 7, "score_percent": 70.0, "difficulty": "medium"},
        {"id": 4, "topic_name": "RAID 5", "total_questions": 4, "correct_count": 4, "score_percent": 100.0, "difficulty": "medium"},
    ]
    res = compute_topic_mastery_and_weaknesses(known, attempts, [])
    by_name = {t["topic_name"]: t for t in res["topics"]}
    assert by_name["RAM - Static and Dynamic"]["status"] == "weak"
    assert by_name["RAM - Static and Dynamic"]["accuracy_percent"] == 0.0
    assert by_name["Gray Code Conversion"]["status"] == "weak"
    assert by_name["BCNF"]["status"] == "developing"
    assert by_name["RAID 5"]["status"] == "strong"
    assert by_name["Deadlock"]["status"] == "untested"


def test_flashcards_do_not_ask_for_formula_when_none_exists():
    pages = [
        {
            "document_id": 1,
            "document_title": "DECA Lecture Notes",
            "page_number": 2,
            "text_content": (
                "Static RAM (SRAM) uses bistable flip-flops and needs no refresh, "
                "whereas Dynamic RAM (DRAM) stores charge in capacitors that leak over time. "
                "Therefore DRAM requires periodic refreshing and is used for main memory."
            ),
        },
        {
            "document_id": 2,
            "document_title": "DBMS Notes",
            "page_number": 1,
            "text_content": (
                "Third Normal Form (3NF) eliminates transitive dependencies so non-key attributes "
                "depend only on candidate keys."
            ),
        },
    ]
    deca_cards = generate_flashcards_from_pages("RAM - Static and Dynamic", 3, pages[:1])
    dbms_cards = generate_flashcards_from_pages("3NF", 2, pages[1:])
    assert deca_cards and all("formula" not in c["front_prompt"].lower() for c in deca_cards)
    assert len({c["front_prompt"] for c in deca_cards}) == len(deca_cards)
    assert dbms_cards and "formula" not in dbms_cards[0]["front_prompt"].lower()


def test_mentor_separates_pyq_from_notes_headings():
    bundle = {
        "citations": [
            {"document_id": 1, "document_title": "DECA Notes", "category": "notes", "page_number": 2, "excerpt": "SRAM uses flip-flops."},
            {"document_id": 2, "document_title": "DECA PYQ 2024", "category": "pyq", "page_number": 1, "excerpt": "Compare SRAM and DRAM. (8 marks)"},
        ],
        "structured": {},
    }
    text = build_local_extractive_answer("Explain SRAM", bundle)
    assert "### Relevant Excerpts From Your Notes" in text
    assert "### Relevant Previous Year Questions" in text
    notes_part = text.split("### Relevant Previous Year Questions")[0]
    assert "DECA Notes" in notes_part
    assert "DECA PYQ 2024" not in notes_part
