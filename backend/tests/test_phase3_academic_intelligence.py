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
        "hard",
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
        assert m["question_type"] in {"conceptual", "application", "comparison", "cause_effect"}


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
