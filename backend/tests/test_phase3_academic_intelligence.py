"""Phase 3 Academic Intelligence unit tests (offline, deterministic)."""

from app.services.pyq_analyzer import analyze_pyq_questions, extract_questions_from_document
from app.services.quiz_generator import generate_grounded_mcqs, validate_mcq_payload
from app.services.syllabus_analyzer import analyze_topics_against_notes
from app.services.viva_engine import evaluate_viva_answer
from app.services.weakness_engine import compute_topic_mastery_and_weaknesses


def test_syllabus_distinguishes_outline_mention_from_explanation():
    res = analyze_topics_against_notes(
        [{"unit_name": "OS", "unit_order": 1, "topics": ["Deadlock Prevention", "SJF"]}],
        [
            {
                "document_id": 1,
                "document_title": "OS Outline",
                "category": "notes",
                "page_number": 1,
                "text_content": "Course outline: Process states, Deadlock Prevention, Banker's algorithm will be discussed.",
            },
            {
                "document_id": 2,
                "document_title": "OS Scheduling",
                "category": "notes",
                "page_number": 1,
                "text_content": "Shortest Job First scheduling selects the process with the smallest CPU burst because it minimizes average waiting time.",
            },
        ],
    )
    by_topic = {t["topic_name"]: t for t in res["topics"]}
    assert by_topic["Deadlock Prevention"]["status"] == "partial"
    assert by_topic["Deadlock Prevention"]["explanation_depth"] == "mention_only"
    assert by_topic["SJF"]["status"] == "covered"
    assert "coverage_reason" in by_topic["SJF"]


def test_pyq_multi_topic_and_same_paper_isolation():
    qs = extract_questions_from_document(
        1,
        "DBMS 2023",
        [
            {
                "page_number": 1,
                "text_content": "Q1. (a) Define BCNF. [5 marks]\n(b) Check BCNF for R(A,B,C). [5 marks]",
            }
        ],
    )
    grouped, repeat_groups = analyze_pyq_questions(
        qs,
        [{"topic_name": "BCNF", "unit_name": "Normalization"}],
    )
    assert len(grouped) == 2
    assert repeat_groups == 0
    assert "BCNF" in grouped[0]["matched_topics"]


def test_quiz_skips_outline_and_generates_typed_mcqs():
    empty_res = generate_grounded_mcqs(
        "ARP Protocol",
        "medium",
        3,
        [{"document_id": 1, "document_title": "Syllabus", "page_number": 1, "text_content": "Unit 3: ARP Protocol, DHCP."}],
    )
    assert empty_res == []

    mcqs = generate_grounded_mcqs(
        "TCP Congestion Control",
        "medium",
        3,
        [
            {
                "document_id": 2,
                "document_title": "CN Notes",
                "page_number": 1,
                "text_content": (
                    "TCP congestion control uses slow start because doubling the window prevents early underutilization. "
                    "Unlike UDP, TCP provides reliable ordered delivery whereas UDP avoids handshake overhead."
                ),
            }
        ],
    )
    assert len(mcqs) >= 1
    for m in mcqs:
        assert not validate_mcq_payload(m)
        assert m["question_type"] in {
            "conceptual", "application", "comparison", "cause_effect",
            "statement_based", "definition_to_term", "scenario_application",
            "formula", "numerical", "contextual_cloze",
        }


def test_viva_rewards_paraphrase_and_penalizes_stuffing_and_contradiction():
    ref = "BCNF requires that for every non-trivial functional dependency X -> Y, X must be a superkey."
    good = evaluate_viva_answer(
        "In Boyce-Codd Normal Form, the left-hand side of every non-trivial functional dependency has to be a superkey.",
        ref,
        "BCNF",
    )
    stuffed = evaluate_viva_answer("bcnf superkey functional dependency bcnf superkey", ref, "BCNF")
    contra = evaluate_viva_answer("In BCNF, X does not need to be a superkey.", ref, "BCNF")
    assert good["score"] >= 6.5
    assert stuffed["score"] <= 4.0
    assert contra["score"] <= 4.0
    assert "follow_up_question" in good


def test_weakness_prevents_single_answer_mastery():
    res = compute_topic_mastery_and_weaknesses(
        ["3NF", "BCNF"],
        [{"id": 1, "topic_name": "3NF", "total_questions": 1, "correct_count": 1, "score_percent": 100.0, "difficulty": "easy"}],
        [],
    )
    by_topic = {t["topic_name"]: t for t in res["topics"]}
    assert by_topic["3NF"]["status"] == "developing"
    assert by_topic["3NF"]["confidence"] == "low"
    assert by_topic["BCNF"]["status"] == "untested"
    assert by_topic["BCNF"]["confidence"] == "none"


def test_pyq_prevents_transitive_same_paper_repeat_bridging():
    questions = [
        {"document_id": 1, "document_title": "DBMS 2023", "page_number": 1, "exam_year": 2023, "marks": 6,
         "question_text": "Define Boyce-Codd Normal Form and explain how it differs from 3NF."},
        {"document_id": 1, "document_title": "DBMS 2023", "page_number": 1, "exam_year": 2023, "marks": 4,
         "question_text": "Check whether relation R(A,B,C,D) with A->B, BC->D is in BCNF."},
        {"document_id": 2, "document_title": "DBMS 2024", "page_number": 1, "exam_year": 2024, "marks": 8,
         "question_text": "State BCNF and contrast it with Third Normal Form using an example."},
    ]
    grouped, _ = analyze_pyq_questions(
        questions,
        [{"topic_name": "BCNF", "unit_name": "Normalization"}, {"topic_name": "3NF", "unit_name": "Normalization"}],
    )
    # Same-paper questions (0 and 1) must never be placed in the same repeat cluster
    if grouped[0]["repeat_group_id"] is not None:
        assert grouped[0]["repeat_group_id"] != grouped[1]["repeat_group_id"]
    assert grouped[0]["repeat_group_id"] is not None
    assert grouped[0]["repeat_group_id"] == grouped[2]["repeat_group_id"]


def test_quiz_generates_comparison_mcq_on_comparative_prose():
    mcqs = generate_grounded_mcqs(
        "Merge Sort vs Quick Sort",
        "medium",
        2,
        [
            {
                "document_id": 1,
                "document_title": "DSA Notes",
                "page_number": 2,
                "text_content": (
                    "Unlike Quick Sort which partitions in place and risks O(n^2) worst-case time, "
                    "Merge Sort guarantees O(n log n) time whereas it requires O(n) auxiliary space. "
                    "Heap Sort provides worst-case logarithmic depth with constant overhead for sequential sorting. "
                    "Radix Sort groups integer keys using positional bucketing across linear passes."
                ),
            }
        ],
    )
    assert any(m["question_type"] == "comparison" for m in mcqs)


def test_viva_partial_credit_for_concise_accurate_answer():
    ref = "Breadth-First Search explores vertices level by level using a FIFO queue and finds shortest paths in unweighted graphs."
    partial = evaluate_viva_answer("BFS uses a queue to traverse level by level.", ref, "BFS")
    irrelevant = evaluate_viva_answer("Ethernet frames use MAC addresses for local delivery.", ref, "BFS")
    assert 4.0 <= partial["score"] <= 8.0
    assert irrelevant["score"] <= 3.5
