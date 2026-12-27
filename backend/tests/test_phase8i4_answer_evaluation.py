"""Permanent regression tests for Phase 8I.4:
Unified Academic Answer Evaluation, Fair Partial Marking, Zero Floor,
and Deterministic Mathematical Answer Checking.
"""

from __future__ import annotations

from app.services.academic_answer_evaluator import evaluate_academic_answer
from app.services.math_answer_evaluator import evaluate_math_answer
from app.services.viva_engine import evaluate_viva_answer


def test_viva_and_mock_exam_use_identical_unified_evaluator():
    q = "Compare SRAM and DRAM."
    ref = "SRAM uses flip-flops and retains data without periodic refreshing, whereas DRAM stores bits in tiny capacitors that leak charge and require periodic refresh cycles."
    ans = "Static RAM stores bits using bistable flip-flops so it never needs refreshing, while dynamic RAM uses charge-leaking capacitors that must be replenished periodically."
    mock_res = evaluate_academic_answer(ans, ref, "SRAM vs DRAM", question_text=q)
    viva_res = evaluate_viva_answer(ans, ref, "SRAM vs DRAM", question_text=q)
    assert mock_res == viva_res
    assert mock_res["score"] >= 8.0


def test_phase8i1_evaluation_regressions_fixed():
    # 1. BCNF terminology synonym
    ref_bcnf = "Boyce-Codd Normal Form (BCNF) requires that for every non-trivial functional dependency X -> Y, X must be a superkey."
    bcnf_res = evaluate_academic_answer(
        "In Boyce-Codd Normal Form, the left-hand side of every non-trivial functional dependency has to be a superkey.",
        ref_bcnf,
        "BCNF",
        "Define BCNF.",
    )
    assert bcnf_res["score"] >= 8.0

    # 2. Fair proportional partial marking: 2 of 4 Coffman conditions -> ~5.0 (not 7.6 Strong!)
    ref_deadlock = "Coffman conditions state that deadlock requires four simultaneous conditions: mutual exclusion, hold and wait, no preemption, and circular wait."
    part_res = evaluate_academic_answer(
        "Deadlock requires mutual exclusion and circular wait among processes.",
        ref_deadlock,
        "Coffman Conditions",
        "List and explain Coffman conditions.",
    )
    assert 4.5 <= part_res["score"] <= 6.0
    assert part_res["clarity_label"] == "Developing"

    # 3. Equivalent math notation (eigenvalues) must NOT be flagged as keyword stuffing
    ref_eig = "For A = [[2, 0], [0, 5]], det(A - lambda * I) = (2 - lambda)(5 - lambda) = 0, so eigenvalues are 2 and 5."
    eig_res = evaluate_academic_answer(
        "Solving det(A - lambda I) = 0 gives lambda_1 = 2 and lambda_2 = 5.",
        ref_eig,
        "Eigenvalues",
        "Find eigenvalues of diag(2, 5).",
    )
    assert eig_res["keyword_stuffing_detected"] is False
    assert eig_res["score"] == 10.0

    # 4. Minor typos tolerance
    typo_res = evaluate_academic_answer(
        "Dedlock requires mutual excluson, hold and wait, no premption, and circular wiat simultaneously.",
        ref_deadlock,
        "Coffman Conditions",
        "Explain Coffman conditions.",
    )
    assert typo_res["score"] >= 7.5

    # 5. Zero floor for empty, idk, copied question, and irrelevant
    for bad in ("", "idk", "I don't know.", "Explain Coffman conditions.", "TCP uses a three-way handshake with SYN and ACK packets."):
        z_res = evaluate_academic_answer(bad, ref_deadlock, "Coffman Conditions", "Explain Coffman conditions.")
        assert z_res["score"] == 0.0, f"Expected 0.0 for {bad!r}, got {z_res['score']}"


def test_deterministic_mathematical_answer_evaluation():
    # Unordered eigenvalues
    r1 = evaluate_math_answer("5 and 2", "Eigenvalues are 2 and 5.", "Find the eigenvalues.")
    assert r1 is not None and r1["score"] == 10.0

    # Unit conversion: 1000 ms == 1 s
    r2 = evaluate_math_answer("1 s", "Average waiting time is 1000 ms.", "Calculate average waiting time.")
    assert r2 is not None and r2["score"] == 10.0

    # Unit mismatch: 20 J vs 20 N
    r3 = evaluate_math_answer("20 J", "Net force F = 20 N.", "Calculate the net force.")
    assert r3 is not None and r3["score"] == 6.0

    # Equivalent fraction/percentage/scientific notation
    r4 = evaluate_math_answer("1/2", "Probability is 0.5.", "Calculate the probability.")
    assert r4 is not None and r4["score"] == 10.0
    r5 = evaluate_math_answer("50%", "Probability is 0.5.", "Calculate the probability.")
    assert r5 is not None and r5["score"] == 10.0
    r6 = evaluate_math_answer("1.5e3", "Result is 1500.", "Calculate the value.")
    assert r6 is not None and r6["score"] == 10.0

    # Wrong numeric value
    r7 = evaluate_math_answer("128 usable hosts", "Usable hosts = 126.", "How many usable hosts in /25?")
    assert r7 is not None and r7["score"] == 0.0

    # Equivalent formula
    r8 = evaluate_math_answer("I * R = V", "Ohm's law states V = I * R.", "State Ohm's law formula.")
    assert r8 is not None and r8["score"] == 10.0


def test_phase8i4a_contradiction_and_entity_swap_fixes():
    # 1. Thermodynamics false-high fix (Case 64)
    r64 = evaluate_academic_answer(
        "Internal energy decreases when heat is added and no work is done.",
        "The first law of thermodynamics states that internal energy change equals heat added minus work done by the system.",
        "Thermodynamics",
        "State the first law of thermodynamics.",
    )
    assert r64["score"] <= 4.0

    # 2. AVL at-least vs at-most bound fix (Case 67)
    r67 = evaluate_academic_answer(
        "An AVL tree allows height differences of at least two at every node.",
        "An AVL tree is a self-balancing binary search tree where the height difference between left and right subtrees is at most one.",
        "AVL Trees",
        "Explain AVL tree balance.",
    )
    assert r67["contradiction_detected"] is True
    assert r67["score"] <= 4.0

    # 3. Regression Testing new vs existing functionality (Case 73)
    r73 = evaluate_academic_answer(
        "Regression testing only checks brand-new features and ignores existing functionality.",
        "Regression testing ensures that new code changes do not break existing verified functionality.",
        "Regression Testing",
        "Define regression testing.",
    )
    assert r73["contradiction_detected"] is True
    assert r73["score"] <= 4.0

    # 4. Reversed Paging & Segmentation (Case 82)
    r82 = evaluate_academic_answer(
        "Paging uses variable-size logical units while segmentation divides memory into fixed-size pages.",
        "Paging divides logical memory into fixed-size pages eliminating external fragmentation, whereas segmentation uses variable-size logical units.",
        "Paging vs Segmentation",
        "Compare Paging and Segmentation.",
    )
    assert r82["contradiction_detected"] is True
    assert r82["score"] <= 4.0

    # 5. Reversed Mutex & Semaphore (Case 89)
    r89 = evaluate_academic_answer(
        "A semaphore enforces strict lock ownership while a mutex is a signaling counter without ownership.",
        "A mutex is a binary lock with strict ownership, whereas a semaphore is a signaling counter without ownership.",
        "Mutex vs Semaphore",
        "Compare Mutex and Semaphore.",
    )
    assert r89["contradiction_detected"] is True
    assert r89["score"] <= 4.0

    # 6. Concise 1NF definition (Case 91) & exact reference feedback consistency
    r91 = evaluate_academic_answer(
        "1NF mandates atomic single-valued attributes with no repeating groups.",
        "First Normal Form requires all attribute values in a table to be atomic without repeating groups.",
        "1NF",
        "Define First Normal Form.",
    )
    assert r91["keyword_stuffing_detected"] is False
    assert r91["score"] >= 7.0

    exact_ref = "SRAM uses flip-flops and retains data without periodic refreshing, whereas DRAM stores bits in tiny capacitors that leak charge and require periodic refresh cycles."
    exact_res = evaluate_academic_answer(exact_ref, exact_ref, "SRAM vs DRAM", "Compare SRAM and DRAM.")
    assert exact_res["score"] == 10.0
    assert exact_res["missing_concepts"] == []
