"""Evaluation of syllabus gap matching and PYQ topic classification on a manually labelled dataset."""

from app.services.pyq_analyzer import analyze_pyq_questions
from app.services.syllabus_analyzer import analyze_topics_against_notes


def test_evaluate_syllabus_matching_and_pyq_classification_on_labelled_dataset():
    """Evaluate syllabus coverage classification and PYQ topic mapping on labelled examples."""
    units = [
        {
            "unit_name": "Unit 1: Relational Databases",
            "unit_order": 1,
            "topics": [
                "Functional Dependency",
                "Boyce-Codd Normal Form",
                "B+ Tree Indexing",
                "ACID Transactions",
                "Two-Phase Locking",
                "Quantum Error Correction",  # Intentionally absent from DBMS notes
            ],
        }
    ]

    note_pages = [
        {
            "document_id": 1,
            "document_title": "DBMS Lecture Notes",
            "page_number": 1,
            "text_content": (
                "Functional Dependency defines attribute constraints where X determines Y. "
                "Boyce-Codd Normal Form (BCNF) ensures every determinant is a superkey."
            ),
        },
        {
            "document_id": 1,
            "document_title": "DBMS Lecture Notes",
            "page_number": 2,
            "text_content": (
                "B+ Tree Indexing stores all data pointers in leaf nodes for fast range queries. "
                "ACID Transactions guarantee Atomicity, Consistency, Isolation, and Durability."
            ),
        },
        {
            "document_id": 1,
            "document_title": "DBMS Lecture Notes",
            "page_number": 3,
            "text_content": "Two-Phase Locking uses growing and shrinking lock phases.",
        },
    ]

    expected_syllabus_labels = {
        "Functional Dependency": {"covered", "partial"},
        "Boyce-Codd Normal Form": {"covered", "partial"},
        "B+ Tree Indexing": {"covered", "partial"},
        "ACID Transactions": {"covered", "partial"},
        "Two-Phase Locking": {"covered", "partial"},
        "Quantum Error Correction": {"missing"},
    }

    syl_result = analyze_topics_against_notes(units, note_pages)
    syl_correct = 0
    for item in syl_result["topics"]:
        if item["status"] in expected_syllabus_labels[item["topic_name"]]:
            syl_correct += 1
    syl_accuracy = syl_correct / len(expected_syllabus_labels)
    print(f"OBSERVED_SYLLABUS_EVAL: {syl_correct}/{len(expected_syllabus_labels)} ({syl_accuracy:.1%})")
    assert syl_accuracy >= 0.8

    # Manually labelled PYQ classification dataset
    syllabus_topics = [
        {"unit_name": "Unit 1", "topic_name": t}
        for t in expected_syllabus_labels
        if t != "Quantum Error Correction"
    ]
    labelled_pyqs = [
        ("Explain Functional Dependency and Armstrong axioms.", "Functional Dependency"),
        ("Define Boyce-Codd Normal Form with an example.", "Boyce-Codd Normal Form"),
        ("Compare B+ Tree Indexing with hash-based indexing.", "B+ Tree Indexing"),
        ("Describe ACID Transactions and durability recovery.", "ACID Transactions"),
        ("How does Two-Phase Locking prevent dirty reads?", "Two-Phase Locking"),
        ("Explain strict Two-Phase Locking protocol.", "Two-Phase Locking"),
    ]
    pyq_inputs = [
        {
            "document_id": 2,
            "document_title": "PYQ 2024",
            "page_number": 1,
            "exam_year": 2024,
            "marks": 10.0,
            "question_text": q_text,
        }
        for q_text, _ in labelled_pyqs
    ]

    classified, _ = analyze_pyq_questions(pyq_inputs, syllabus_topics)
    pyq_correct = sum(
        1
        for pred, (_, expected_topic) in zip(classified, labelled_pyqs)
        if pred["topic_name"] == expected_topic
    )
    pyq_accuracy = pyq_correct / len(labelled_pyqs)
    print(f"OBSERVED_PYQ_EVAL: {pyq_correct}/{len(labelled_pyqs)} ({pyq_accuracy:.1%})")
    assert pyq_accuracy >= 0.8
