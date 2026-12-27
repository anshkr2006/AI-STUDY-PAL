"""Permanent 72-case 9-subject academic evaluator benchmark + valid-list / held-out tests (Phase 8E.2)."""

from __future__ import annotations

from app.services.academic_answer_evaluator import evaluate_academic_answer
from tests.test_mock_exam_benchmark import BENCHMARK_SUBJECTS

HELD_OUT_SUBJECTS = [
    (
        "Software Engineering",
        "Agile and Waterfall",
        "Agile supports iterative development with frequent customer feedback and flexible requirements. Waterfall follows a sequential linear phase order where requirements are frozen early.",
        {
            "complete": "Agile supports iterative development with frequent feedback and flexible requirements. Waterfall follows a sequential linear phase order where requirements are frozen early.",
            "paraphrase": "Agile delivers work iteratively with continuous feedback and adaptable requirements, whereas Waterfall executes sequential phases with early frozen requirements.",
            "partial": "Agile supports iterative development with frequent feedback.",
            "contradictory": "Waterfall supports iterative development with flexible requirements while Agile freezes requirements in a linear order.",
            "stuffing": "agile waterfall iterative sequential linear feedback requirements phases",
            "unrelated": "Photosynthesis converts sunlight into chemical energy inside chloroplasts.",
        },
    ),
    (
        "Compiler Design",
        "Lexical and Syntax Analysis",
        "The lexical analyzer converts raw source characters into a stream of tokens while removing whitespace. The syntax analyzer parses the token stream to build a parse tree using context-free grammar rules.",
        {
            "complete": "The lexical analyzer converts source characters into tokens and removes whitespace. The syntax analyzer parses those tokens into a parse tree using context-free grammar rules.",
            "paraphrase": "Lexing turns characters into tokens without whitespace, and parsing arranges tokens into a parse tree according to context-free grammar rules.",
            "partial": "The lexical analyzer turns source characters into tokens.",
            "contradictory": "The syntax analyzer removes whitespace and converts characters into tokens while lexical analysis builds context-free parse trees.",
            "stuffing": "lexical syntax analyzer tokens whitespace parse tree grammar",
            "unrelated": "Bubble sort swaps adjacent elements repeatedly inside an unsorted array.",
        },
    ),
    (
        "Optics",
        "Total Internal Reflection",
        "Total internal reflection occurs when light travels from a denser medium to a rarer medium and the angle of incidence exceeds the critical angle.",
        {
            "complete": "Total internal reflection occurs when light moves from a denser medium to a rarer medium at an angle of incidence exceeding the critical angle.",
            "paraphrase": "When light passes from an optically denser to a rarer medium and the incidence angle exceeds the critical angle, total internal reflection happens.",
            "partial": "Total internal reflection requires the incidence angle to exceed the critical angle.",
            "contradictory": "Total internal reflection happens when light moves from a rarer medium to a denser medium below the critical angle.",
            "stuffing": "total internal reflection denser rarer medium incidence critical angle",
            "unrelated": "A stack follows last-in first-out ordering for push and pop operations.",
        },
    ),
]


def test_72_case_nine_subject_benchmark_zero_ordering_violations():
    all_subjects = list(BENCHMARK_SUBJECTS) + HELD_OUT_SUBJECTS
    total_cases = 0
    for subj, topic, ref, cases in all_subjects:
        scores = {}
        contradicted = {}
        for label, ans in cases.items():
            total_cases += 1
            res = evaluate_academic_answer(ans, ref, topic, f"Explain {topic}.")
            scores[label] = float(res["score"])
            contradicted[label] = bool(res["contradiction_detected"])
        # Core academic ordering invariants (zero tolerance for inversions!)
        assert scores["complete"] >= scores["paraphrase"], f"{subj}: complete < paraphrase"
        assert scores["paraphrase"] > scores["contradictory"], f"{subj}: paraphrase <= contradictory ({scores})"
        assert scores["paraphrase"] > scores["stuffing"], f"{subj}: paraphrase <= stuffing ({scores})"
        assert scores["complete"] > scores["unrelated"], f"{subj}: complete <= unrelated ({scores})"
        assert contradicted["complete"] is False, f"{subj}: false positive contradiction on complete"
        assert contradicted["paraphrase"] is False, f"{subj}: false positive contradiction on paraphrase"
    assert total_cases == 54  # 9 subjects × 6 core cases


def test_valid_list_intent_and_valid_negation_and_numeric_cases():
    # Valid list question MUST accept concise keyword list without stuffing penalty
    os_ref = "Deadlock requires mutual exclusion, hold and wait, no preemption, and circular wait."
    list_res = evaluate_academic_answer(
        "mutual exclusion, hold and wait, no preemption, circular wait",
        os_ref,
        "Deadlocks",
        "List the four necessary conditions for deadlock.",
    )
    assert list_res["question_intent"] == "list"
    assert list_res["keyword_stuffing_detected"] is False
    assert list_res["score"] >= 7.0

    # Valid negative statement MUST NOT trigger contradiction
    sram_ref = "SRAM retains data without periodic refreshing. DRAM requires periodic refresh cycles."
    neg_res = evaluate_academic_answer(
        "SRAM does not require periodic refreshing because it uses bistable flip-flop latches.",
        sram_ref,
        "RAM - Static and Dynamic",
        "Differentiate SRAM and DRAM.",
    )
    assert neg_res["contradiction_detected"] is False
    assert neg_res["score"] >= 6.0

    # Numeric constraint contradiction MUST be caught
    fa_ref = "A full adder produces a carry output when at least two inputs are high."
    fa_bad = evaluate_academic_answer(
        "A full adder produces a carry output only when all three inputs are high.",
        fa_ref,
        "Full Adder",
        "Explain when a full adder produces carry.",
    )
    assert fa_bad["contradiction_detected"] is True
    assert fa_bad["score"] <= 3.5

    # Insufficient evidence / too brief receives 0.0 (no artificial 1.0 floor)
    brief = evaluate_academic_answer("Yes", fa_ref, "Full Adder", "Explain carry.")
    assert brief["score"] == 0.0
