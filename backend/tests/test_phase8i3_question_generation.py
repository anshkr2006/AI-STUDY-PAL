"""Permanent regression tests for Phase 8I.3:
Intelligent Academic Question Generation V2 (Multi-Strategy, Numerical,
Distractor Quality, Genuine Difficulty, Validation, and API Compatibility).
"""

from __future__ import annotations

from app.services.academic_fact_extractor import extract_facts_from_pages
from app.services.numerical_question_engine import generate_numerical_mcqs
from app.services.quiz_generator import (
    generate_grounded_mcqs,
    generate_grounded_mcqs_with_diagnostics,
    validate_mcq_payload,
)


def _sample_os_pages() -> list[dict[str, object]]:
    return [
        {
            "document_id": 1,
            "document_title": "os_notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "CPU Scheduling Algorithms:\n"
                "First Come First Served (FCFS) schedules processes in arrival order and suffers from the convoy effect.\n"
                "Shortest Job First (SJF) selects the process with the smallest CPU burst time, minimizing average waiting time.\n"
                "Round Robin assigns a fixed time quantum q to each ready process in circular order to ensure fairness.\n\n"
                "Deadlock:\n"
                "A deadlock is a permanent blocking state where each process holds a resource and waits for another.\n"
                "Coffman Conditions require four simultaneous conditions: mutual exclusion, hold and wait, no preemption, and circular wait.\n"
                "When circular wait is broken, deadlock cannot occur.\n"
            ),
        }
    ]


def test_multi_strategy_generation_beyond_cloze():
    pages = _sample_os_pages()
    res = generate_grounded_mcqs_with_diagnostics("CPU Scheduling Algorithms", "medium", 8, pages)
    qs = res["questions"]
    assert len(qs) >= 2
    q_types = {q["question_type"] for q in qs}
    # Must include non-cloze strategies (e.g., numerical, statement_based, definition_to_term, cause_effect)
    assert len(q_types - {"contextual_cloze"}) >= 2
    for q in qs:
        assert not validate_mcq_payload(q)
        assert len({o.lower() for o in q["options"]}) == 4
        assert q["source_reference"]["document_title"] == "os_notes.pdf"


def test_verified_numerical_families_and_worked_solutions():
    pages = [
        {
            "document_id": 2,
            "document_title": "multi_num.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "CPU Scheduling Algorithms:\n"
                "First Come First Served (FCFS) schedules processes in arrival order.\n\n"
                "IPv4 Subnetting:\n"
                "A /26 subnet mask leaves 6 host bits, providing 2^6 - 2 = 62 usable host addresses per subnet.\n\n"
                "Ohm's Law:\n"
                "Voltage across an ohmic resistor is proportional to current: V = I * R.\n\n"
                "Eigenvalues and Eigenvectors:\n"
                "Eigenvalues are found by solving det(A - lambda * I) = 0.\n\n"
                "Bayes Theorem:\n"
                "Bayes theorem relates conditional probabilities via P(A|B) = P(B|A) * P(A) / P(B).\n"
            ),
        }
    ]
    for topic, expected_family, expected_ans in [
        ("CPU Scheduling Algorithms", "fcfs_waiting_time", "10 ms"),
        ("IPv4 Subnetting", "ipv4_cidr_25", "126 usable hosts"),
        ("Ohm's Law", "ohms_law", "24 V"),
        ("Eigenvalues and Eigenvectors", "matrix_eigenvalues", "3 and 7"),
        ("Bayes Theorem", "bayes_theorem", "0.4"),
    ]:
        facts, _ = extract_facts_from_pages(topic, pages)
        num_qs = generate_numerical_mcqs(topic, "medium", facts)
        assert num_qs, f"Expected numerical MCQ for {topic}"
        match = next((q for q in num_qs if q["numerical_family"] == expected_family), None)
        assert match is not None
        assert match["options"][match["correct_index"]] == expected_ans
        assert "Worked Solution" in match["explanation"]
        assert len({o.lower() for o in match["options"]}) == 4


def test_hard_difficulty_does_not_pad_with_easy_cloze_and_reports_honest_shortage():
    pages = [
        {
            "document_id": 3,
            "document_title": "sparse.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Query Optimization:\n"
                "Cost-based optimizers select query execution plans.\n"
            ),
        }
    ]
    res = generate_grounded_mcqs_with_diagnostics("Query Optimization", "hard", 10, pages)
    assert res["generated"] < 10
    assert res["shortage"] > 0
    assert res["shortage_reason"] is not None
    assert all(q["question_type"] != "contextual_cloze" for q in res["questions"])


def test_comparison_and_scenario_condition_mcqs():
    pages = _sample_os_pages() + [
        {
            "document_id": 4,
            "document_title": "cn_notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "TCP vs UDP:\n"
                "TCP is connection-oriented and guarantees reliable delivery, whereas UDP is connectionless with lower overhead.\n"
            ),
        }
    ]
    cmp_qs = generate_grounded_mcqs("TCP vs UDP", "medium", 3, pages)
    assert any(q["question_type"] == "comparison" for q in cmp_qs)

    hard_qs = generate_grounded_mcqs("Deadlock", "hard", 4, pages)
    assert any(q["question_type"] == "scenario_application" for q in hard_qs)
    sc_q = next(q for q in hard_qs if q["question_type"] == "scenario_application")
    assert "NOT" in sc_q["question_text"]


def test_article_stripping_preserves_words_starting_with_a_an_the():
    from app.services.academic_fact_extractor import clean_extracted_concept

    cases = [
        ("An AVL tree", "AVL tree"),
        ("A process", "process"),
        ("The Banker's Algorithm", "Banker's Algorithm"),
        ("Agile", "Agile"),
        ("Atomicity", "Atomicity"),
        ("Algorithm", "Algorithm"),
        ("Analysis", "Analysis"),
        ("Android", "Android"),
        ("Anatomy", "Anatomy"),
        ("Theorem", "Theorem"),
        ("Thermodynamics", "Thermodynamics"),
        ("Artificial Intelligence", "Artificial Intelligence"),
    ]
    for raw, expected in cases:
        assert clean_extracted_concept(raw) == expected


def test_cause_effect_direction_and_no_corrupted_reversals():
    pages = [
        {
            "document_id": 10,
            "document_title": "se_notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Agile vs Waterfall:\n"
                "Agile is an iterative development methodology that delivers working increments in short sprints.\n"
                "Because Agile incorporates continuous stakeholder feedback, it reduces late requirement-mismatch risk.\n"
            ),
        },
        {
            "document_id": 11,
            "document_title": "dbms_notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "ACID Properties:\n"
                "Atomicity requires a transaction to execute all its operations or none at all.\n"
                "First Normal Form (1NF) requires all attribute values to be atomic without repeating groups.\n"
            ),
        },
    ]
    se_qs = generate_grounded_mcqs("Agile vs Waterfall", "medium", 5, pages)
    ce_qs = [q for q in se_qs if q["question_type"] == "cause_effect"]
    assert ce_qs
    for q in ce_qs:
        assert "late requirement-mismatch risk" not in q["question_text"] or "if" not in q["question_text"].lower()
        assert not q["options"][q["correct_index"]].endswith("it.")

    db_qs = generate_grounded_mcqs("ACID Properties", "medium", 5, pages)
    for q in db_qs:
        joined = " ".join(q["options"]).lower()
        assert "multi-valuedity" not in joined


def test_strict_difficulty_and_unbiased_shuffling_distribution():
    from collections import Counter
    pages = _sample_os_pages()
    easy_qs = generate_grounded_mcqs("CPU Scheduling Algorithms", "easy", 5, pages)
    assert all(q["difficulty"] == "easy" for q in easy_qs)

    med_qs = generate_grounded_mcqs("CPU Scheduling Algorithms", "medium", 5, pages)
    assert all(q["difficulty"] == "medium" for q in med_qs)

    # Verify unbiased option shuffling across 1000 instances using SystemRandom (production default)
    import random
    from app.services.quiz_generator import _pack_options
    rng = random.SystemRandom()
    counts = Counter()
    for _ in range(1000):
        _, idx = _pack_options("Correct", ["Dist1", "Dist2", "Dist3"], rng)
        counts[idx] += 1
    for pos in range(4):
        assert 190 <= counts[pos] <= 310, f"Position {pos} biased: {counts}"


def test_remaining_numerical_families():
    pages = [
        {
            "document_id": 20,
            "document_title": "all_num.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Banker's Algorithm:\n"
                "It maintains Available, Max, Allocation, and Need matrices where Need[i][j] = Max[i][j] - Allocation[i][j].\n\n"
                "Newton's Second Law:\n"
                "Net force equals mass times acceleration: F = dp/dt = m * a.\n\n"
                "Price Elasticity of Demand:\n"
                "E_d = (% change in Q_d) / (% change in P).\n\n"
                "Master Theorem:\n"
                "For T(n) = a * T(n / b) + f(n), if f(n) = Theta(n^(log_b(a))), then T(n) = Theta(n^(log_b(a)) * log n).\n"
            ),
        }
    ]
    for topic, fam, ans in [
        ("Banker's Algorithm", "banker_need", "5 units"),
        ("Newton's Second Law", "newtons_second_law", "20 N"),
        ("Price Elasticity of Demand", "price_elasticity", "-3 (elastic)"),
        ("Master Theorem", "master_theorem", "Theta(n^2 log n)"),
    ]:
        facts, _ = extract_facts_from_pages(topic, pages)
        num_qs = generate_numerical_mcqs(topic, "medium", facts)
        match = next((q for q in num_qs if q["numerical_family"] == fam), None)
        assert match is not None
        assert match["options"][match["correct_index"]] == ans
