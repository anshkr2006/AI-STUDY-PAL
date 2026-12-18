"""Regression tests for syllabus extraction, abbreviation matching, PYQ specificity,
quiz content sufficiency, assignment-vs-notes distinction, and coverage scoring.
"""

from app.services.nlp_service import extract_syllabus_units_and_topics, keyword_overlap_score
from app.services.pyq_analyzer import analyze_pyq_questions
from app.services.quiz_generator import generate_grounded_mcqs
from app.services.syllabus_analyzer import analyze_topics_against_notes


def test_preserves_single_letter_topics_with_category_context():
    """Single-letter topics like D, T, A, B, C must be preserved instead of dropped."""
    pages = [
        {
            "page_number": 1,
            "text_content": (
                "Unit 1: Sequential Elements\n"
                "Latches: S-R, J-K, D, T.\n"
                "Unit 2: Nutrition Basics\n"
                "Vitamins: A, B, C, D."
            ),
        }
    ]
    units = extract_syllabus_units_and_topics(pages)
    assert len(units) == 2
    assert "Latches: D" in units[0]["topics"]
    assert "Latches: T" in units[0]["topics"]
    assert "Vitamins: A" in units[1]["topics"]
    assert "Vitamins: D" in units[1]["topics"]


def test_hyphenated_abbreviation_and_compound_matching():
    """Compound/hyphenated technical terms like UV-EPROM or Self-Attention match sub-terms."""
    assert keyword_overlap_score("UV-EPROM", "EPROM can be erased with ultraviolet light.") >= 0.65
    assert keyword_overlap_score("Self-Attention", "Transformer Attention layers weight tokens.") >= 0.65


def test_pyq_prioritizes_specific_topic_over_generic_tool_term():
    """Primary clause topic (Full Adder / Multiplexer) beats instrumental generic term (Logic Gates)."""
    topics = [
        {"unit_name": "Unit 1", "topic_name": "Logic Gates: Concepts"},
        {"unit_name": "Unit 3", "topic_name": "Adders"},
        {"unit_name": "Unit 3", "topic_name": "Multiplexers"},
    ]
    questions = [
        {
            "document_id": 1,
            "document_title": "PYQ 2025",
            "page_number": 1,
            "exam_year": 2025,
            "marks": 5.0,
            "question_text": "Design a full adder using logic gates and write its truth table.",
        },
        {
            "document_id": 1,
            "document_title": "PYQ 2025",
            "page_number": 1,
            "exam_year": 2025,
            "marks": 5.0,
            "question_text": "Implement a 4:1 multiplexer using logic gates.",
        },
    ]
    analyzed, _ = analyze_pyq_questions(questions, topics)
    assert analyzed[0]["topic_name"] == "Adders"
    assert analyzed[1]["topic_name"] == "Multiplexers"


def test_quiz_skips_headers_and_assignment_prompts_when_prose_insufficient():
    """Quiz generation must skip document headers and imperative questions with no prose."""
    assignment_only_pages = [
        {
            "document_id": 10,
            "document_title": "Tutorial_Sheet_1",
            "page_number": 1,
            "text_content": (
                "FACULTY: TUTORIAL SHEET\n"
                "Department: CSE Class: BTech Semester: III\n"
                "Name of Faculty: Dr. Jane Doe\n"
                "Q1. Differentiate between SRAM and DRAM on the basis of speed and cost.\n"
                "Q2. Explain the functions of cache memory and virtual memory.\n"
            ),
        }
    ]
    assert generate_grounded_mcqs("SRAM and DRAM", "medium", 3, assignment_only_pages) == []

    lecture_pages = [
        {
            "document_id": 11,
            "document_title": "Memory_Lecture_Notes",
            "page_number": 1,
            "text_content": (
                "Static RAM stores each bit using bistable flip-flop circuits without needing periodic refresh. "
                "Dynamic RAM stores each bit as an electrical charge in a tiny capacitor that leaks over time."
            ),
        }
    ]
    mcqs = generate_grounded_mcqs("Static RAM", "medium", 2, lecture_pages)
    assert len(mcqs) >= 1
    assert all("Department:" not in q["question_text"] for q in mcqs)


def test_distinguishes_assignment_mentions_from_explanatory_notes_and_reports_formula():
    """Assignment mentions must not mark topics as fully covered; formula fields must match."""
    units = [
        {
            "unit_name": "Unit 1: Memory & Logic",
            "unit_order": 1,
            "topics": ["Cache Memory", "Paging", "Quantum Gates"],
        }
    ]
    pages = [
        {
            "document_id": 1,
            "document_title": "Lecture_Notes_Unit1",
            "page_number": 1,
            "text_content": (
                "Cache Memory is a high-speed SRAM buffer placed between the CPU and main memory "
                "to reduce average memory access latency."
            ),
        },
        {
            "document_id": 2,
            "document_title": "Assignment_1",
            "page_number": 1,
            "text_content": "Q1. Explain Paging and page replacement.\nQ2. Compare Paging and Segmentation.",
        },
    ]
    result = analyze_topics_against_notes(units, pages)
    by_topic = {t["topic_name"]: t for t in result["topics"]}

    assert by_topic["Cache Memory"]["status"] == "covered"
    assert by_topic["Cache Memory"]["coverage_type"] == "explanatory"

    assert by_topic["Paging"]["status"] == "partial"
    assert by_topic["Paging"]["coverage_type"] == "assignment_mention"
    assert by_topic["Paging"]["coverage_score"] <= 0.39

    assert by_topic["Quantum Gates"]["status"] == "missing"
    assert result["assignment_only_count"] == 1
    assert result["covered_rate"] == round((result["covered_count"] / result["total_topics"]) * 100, 1)
    expected_overall = round(
        (sum(t["coverage_score"] for t in result["topics"]) / result["total_topics"]) * 100, 1
    )
    assert result["overall_coverage"] == expected_overall
    assert "overall_coverage" in result["scoring_formula"]
