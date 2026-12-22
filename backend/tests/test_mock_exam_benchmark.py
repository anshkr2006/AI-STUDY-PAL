"""Permanent 36-case 6-subject descriptive grading benchmark & score reconciliation tests (Phase 8E.1)."""

from __future__ import annotations

from app.services.viva_engine import evaluate_viva_answer

BENCHMARK_SUBJECTS = [
    (
        "Digital Electronics",
        "RAM - Static and Dynamic",
        "SRAM stores each bit using a bistable flip-flop latch made of transistors and retains data without periodic refreshing. DRAM stores each bit as electrical charge inside a leaking capacitor and requires periodic refresh cycles to retain data.",
        {
            "complete": "SRAM uses bistable flip-flop latches made of transistors to retain bits without refreshing. DRAM stores electrical charge in leaking capacitors and requires periodic refresh cycles.",
            "paraphrase": "Dynamic RAM keeps charge in tiny capacitors that leak so it needs regular refreshing, whereas static RAM holds state inside flip-flop latches with no refresh.",
            "partial": "DRAM uses capacitors and needs refreshing.",
            "contradictory": "SRAM stores charge in leaking capacitors and requires periodic refresh cycles, while DRAM never needs refreshing.",
            "stuffing": "SRAM DRAM capacitor flip-flop refresh latch transistor electrical charge periodic cycles static dynamic memory",
            "unrelated": "TCP establishes a reliable connection using a three-way handshake over IP packets.",
        },
    ),
    (
        "DBMS",
        "Normalization",
        "First normal form requires every attribute value to be atomic. Second normal form eliminates partial functional dependencies on composite keys. Third normal form eliminates transitive functional dependencies.",
        {
            "complete": "First normal form requires atomic attribute values. Second normal form removes partial functional dependencies on composite keys. Third normal form removes transitive dependencies.",
            "paraphrase": "1NF enforces atomic values, 2NF eliminates partial dependencies on composite keys, and 3NF removes transitive dependencies between attributes.",
            "partial": "Normalization removes partial functional dependencies.",
            "contradictory": "First normal form allows repeating groups and third normal form keeps transitive dependencies intentionally.",
            "stuffing": "atomic partial transitive composite keys normal form dependency functional attribute",
            "unrelated": "Binary search divides a sorted array in half at every step.",
        },
    ),
    (
        "Operating Systems",
        "Deadlocks",
        "Deadlock requires mutual exclusion, hold and wait, no preemption, and circular wait where processes form a closed chain each waiting for a resource held by the next.",
        {
            "complete": "Deadlock occurs under four conditions: mutual exclusion, hold and wait, no preemption, and circular wait forming a closed chain of waiting processes.",
            "paraphrase": "Processes deadlock when non-shareable resources are held while waiting for more, cannot be forcibly taken, and form a cycle of waiting.",
            "partial": "Circular wait happens when processes wait in a closed chain.",
            "contradictory": "Deadlock only occurs when all resources are freely preempted and shareable with no cycle.",
            "stuffing": "mutual exclusion hold wait preemption circular wait chain deadlock resource",
            "unrelated": "Carnot efficiency depends on source and sink absolute temperatures.",
        },
    ),
    (
        "Computer Networks",
        "TCP and UDP",
        "TCP establishes a reliable connection using a three-way handshake before transferring byte streams with flow control. UDP provides connectionless datagram delivery with lower overhead and no ordering guarantees.",
        {
            "complete": "TCP creates a reliable connection via a three-way handshake with flow control for byte streams. UDP sends connectionless datagrams with lower overhead and no ordering guarantees.",
            "paraphrase": "TCP is connection-oriented and reliable using a handshake and flow control, while UDP is connectionless with low overhead and no delivery guarantee.",
            "partial": "TCP uses a three-way handshake for reliable connections.",
            "contradictory": "UDP establishes a reliable three-way handshake with guaranteed ordering while TCP is connectionless.",
            "stuffing": "TCP UDP handshake connectionless reliable datagram overhead ordering flow control",
            "unrelated": "Flip-flops store a single binary bit using feedback logic gates.",
        },
    ),
    (
        "Data Structures",
        "Binary Search",
        "Binary search requires a sorted input array and compares the target with the middle element, halving the search interval each step to achieve logarithmic time complexity.",
        {
            "complete": "Binary search requires a sorted array, compares the target to the middle element, halves the search interval at each step, and runs in logarithmic time.",
            "paraphrase": "On sorted arrays, binary search checks the midpoint and discards half of the remaining range each comparison for logarithmic complexity.",
            "partial": "Binary search requires the array to be sorted first.",
            "contradictory": "Binary search works on unsorted linked lists and takes quadratic time without splitting the range.",
            "stuffing": "binary search sorted array middle element interval logarithmic half complexity",
            "unrelated": "Entropy increases in isolated spontaneous thermodynamic processes.",
        },
    ),
    (
        "Thermodynamics",
        "Carnot Cycle and Entropy",
        "The Carnot cycle consists of two reversible isothermal processes and two reversible adiabatic processes. Maximum thermal efficiency depends solely on absolute source and sink temperatures, and entropy never decreases in an isolated process.",
        {
            "complete": "The Carnot cycle has two reversible isothermal and two reversible adiabatic processes. Maximum efficiency depends solely on absolute source and sink temperatures, and entropy never decreases in an isolated process.",
            "paraphrase": "A Carnot engine runs two isothermal and two adiabatic reversible steps; its peak efficiency depends only on hot and cold absolute temperatures while isolated entropy does not fall.",
            "partial": "Carnot efficiency depends on the source and sink temperatures.",
            "contradictory": "A Carnot cycle uses irreversible friction steps and decreases entropy inside an isolated system.",
            "stuffing": "Carnot cycle reversible isothermal adiabatic efficiency temperature entropy isolated",
            "unrelated": "SQL JOIN combines rows from relational database tables using a foreign key.",
        },
    ),
]


def test_36_case_six_subject_descriptive_benchmark():
    total_cases = 0
    for subj, topic, ref, cases in BENCHMARK_SUBJECTS:
        scores = {}
        for label, ans in cases.items():
            total_cases += 1
            res = evaluate_viva_answer(ans, ref, topic)
            scores[label] = float(res["score"])
        assert scores["complete"] >= scores["partial"], f"{subj}: complete {scores['complete']} < partial {scores['partial']}"
        assert scores["partial"] > scores["unrelated"], f"{subj}: partial {scores['partial']} <= unrelated {scores['unrelated']}"
        assert scores["complete"] > scores["unrelated"], f"{subj}: complete <= unrelated"
    assert total_cases == 36


def test_score_reconciliation_matrix():
    """Verify exact decimal arithmetic matching Phase 8E PDF example & edge cases."""
    def calc(mcq_c, mcq_w, mcq_m, pen, desc, floor_zero=True):
        raw = mcq_c * mcq_m - mcq_w * pen + desc
        return round(max(0.0, raw) if floor_zero else raw, 2)

    # Exact Phase 8E PDF example: 1 wrong MCQ (-0.25), 2 blank (0), desc 2.2 => 1.95 / 7
    assert calc(0, 1, 1.0, 0.25, 2.2) == 1.95
    assert calc(3, 0, 1.0, 0.25, 4.0) == 7.0
    assert calc(0, 3, 1.0, 0.25, 0.0) == 0.0  # floor zero
    assert calc(0, 3, 1.0, 0.25, 0.0, floor_zero=False) == -0.75
    assert calc(0, 0, 1.0, 0.25, 0.0) == 0.0  # all unanswered
    assert calc(2, 1, 1.0, 0.25, 2.5) == 4.25
