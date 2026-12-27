"""Permanent regression tests for Phase 8I.2:
Academic Content Cleaning, Sentence-Aware Chunking, Topic Isolation,
Math/Code/Table Preservation, and Source Traceability.
"""

from __future__ import annotations

import pymupdf

from app.services.content_cleaner import clean_document_pages, split_into_sections
from app.services.evidence_selector import (
    is_usable_answer_sentence,
    select_explanatory_evidence,
)
from app.services.nlp_service import chunk_document_pages
from app.services.pdf_extractor import extract_pdf_pages


def test_repeated_header_footer_and_single_page_chrome_removed():
    pages = [
        {
            "document_id": 1,
            "document_title": "os.pdf",
            "page_number": 1,
            "text_content": (
                "CS301 Operating Systems — Lecture Notes\n"
                "Deadlock:\n"
                "A deadlock occurs when processes wait indefinitely for resources.\n"
                "Department of Computer Science | Page 1 of 2"
            ),
        },
        {
            "document_id": 1,
            "document_title": "os.pdf",
            "page_number": 2,
            "text_content": (
                "CS301 Operating Systems — Lecture Notes\n"
                "Thrashing:\n"
                "Thrashing occurs when paging overhead exceeds execution time.\n"
                "Department of Computer Science | Page 2 of 2"
            ),
        },
    ]
    cleaned = clean_document_pages(pages)
    for p in cleaned:
        txt = p["cleaned_text"]
        assert "CS301 Operating Systems" not in txt
        assert "Department of Computer Science" not in txt
        assert "Page 1 of 2" not in txt
        assert "Page 2 of 2" not in txt
        # Original text preserved untouched
        assert "CS301 Operating Systems" in p["raw_text"]

    # Single-page document chrome removal
    single = clean_document_pages(
        [
            {
                "document_id": 2,
                "document_title": "cn.pdf",
                "page_number": 1,
                "text_content": (
                    "CS303 Computer Networks — Lecture Notes\n"
                    "ARP:\n"
                    "Address Resolution Protocol maps IPv4 addresses to MAC addresses.\n"
                    "For example, a host broadcasts an ARP request on the LAN.\n"
                    "CN Notes | Page 1 of 1"
                ),
            }
        ]
    )
    assert "CS303 Computer Networks" not in single[0]["cleaned_text"]
    assert "Page 1 of 1" not in single[0]["cleaned_text"]
    assert "Address Resolution Protocol maps IPv4 addresses to MAC addresses." in single[0]["cleaned_text"]


def test_legitimate_academic_terms_like_department_page_example_preserved():
    pages = [
        {
            "document_id": 3,
            "document_title": "db_os.pdf",
            "page_number": 1,
            "text_content": (
                "University Database Schema:\n"
                "Each Department entity in the University schema has a unique department_id.\n"
                "The Page Table in Chapter 4 maps virtual pages to physical frames, for example 4 KB pages."
            ),
        }
    ]
    cleaned = clean_document_pages(pages)
    txt = cleaned[0]["cleaned_text"]
    assert "Department entity" in txt
    assert "University schema" in txt
    assert "Page Table in Chapter 4" in txt
    assert "for example 4 KB pages" in txt


def test_hyphenation_repair_and_no_mid_word_truncation():
    long_sentences = " ".join(
        [f"Sentence number {i} explains virtual memory fragmen-\ntation and paging overhead clearly." for i in range(1, 25)]
    )
    pages = [
        {
            "document_id": 4,
            "document_title": "long.pdf",
            "page_number": 1,
            "text_content": f"Virtual Memory:\n{long_sentences}",
        }
    ]
    chunks = chunk_document_pages(pages, chunk_size=450, overlap=80)
    assert len(chunks) >= 3
    for ch in chunks:
        # Hyphenation repaired
        assert "fragmen-\ntation" not in ch.text
        assert "fragmentation" in ch.text
        # Never starts mid-word lowercase
        body = ch.text.split(":\n", 1)[-1].strip()
        assert body[0].isupper(), f"Chunk started mid-sentence/mid-word: {body[:40]!r}"


def test_cross_page_continuation_and_non_merging_boundaries():
    # Case A: genuine mid-sentence continuation across pages 1 -> 2
    cont_pages = [
        {
            "document_id": 5,
            "user_id": 10,
            "document_title": "algo.pdf",
            "page_number": 1,
            "text_content": "Dynamic Programming:\nDynamic programming solves overlapping subproblems by",
        },
        {
            "document_id": 5,
            "user_id": 10,
            "document_title": "algo.pdf",
            "page_number": 2,
            "text_content": "storing intermediate results in a memoization table.",
        },
    ]
    chunks = chunk_document_pages(cont_pages, merge_cross_page=True)
    assert len(chunks) == 1
    assert "by storing intermediate results" in chunks[0].text
    assert chunks[0].page_number == 1
    assert chunks[0].page_end == 2
    assert chunks[0].source_pages == (1, 2)

    # Case B: different documents/users NEVER merge even if page 1 lacks terminal period
    cross_doc = [
        {"document_id": 5, "user_id": 10, "document_title": "a.pdf", "page_number": 1, "text_content": "Incomplete line"},
        {"document_id": 6, "user_id": 10, "document_title": "b.pdf", "page_number": 2, "text_content": "different document"},
        {"document_id": 5, "user_id": 11, "document_title": "a.pdf", "page_number": 2, "text_content": "different user"},
    ]
    iso_chunks = chunk_document_pages(cross_doc, merge_cross_page=True)
    assert len(iso_chunks) == 3


def test_strict_heading_scoped_topic_isolation():
    cn_pages = [
        {
            "document_id": 7,
            "document_title": "cn_notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "TCP vs UDP:\n"
                "TCP is a connection-oriented transport protocol providing reliable ordered delivery.\n"
                "UDP is connectionless with low header overhead.\n\n"
                "IPv4 Subnetting:\n"
                "A /26 subnet mask leaves 6 host bits, providing 62 usable host addresses.\n\n"
                "ARP:\n"
                "Address Resolution Protocol maps a 32-bit IPv4 address to a 48-bit MAC address.\n"
            ),
        }
    ]
    tcp_ev = select_explanatory_evidence("TCP vs UDP", cn_pages, max_results=3)
    assert tcp_ev and "connection-oriented" in tcp_ev[0]["excerpt"]
    assert all("Address Resolution Protocol" not in e["excerpt"] for e in tcp_ev)

    sub_ev = select_explanatory_evidence("IPv4 Subnetting", cn_pages, max_results=3)
    assert sub_ev and "62 usable host" in sub_ev[0]["excerpt"]
    assert all("Address Resolution Protocol" not in e["excerpt"] for e in sub_ev)


def test_math_code_and_table_preservation_and_provenance():
    pages = [
        {
            "document_id": 8,
            "document_title": "math_cs.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Eigenvalues and Eigenvectors:\n"
                "det(A - lambda * I) = 0\n"
                "Solving the characteristic equation yields eigenvalues 2 and 5.\n\n"
                "Table: Complexity Comparison\n"
                "Algorithm | Best | Worst\n"
                "MergeSort | O(n log n) | O(n log n)\n"
            ),
        }
    ]
    assert is_usable_answer_sentence("det(A - lambda * I) = 0")
    assert is_usable_answer_sentence("MergeSort | O(n log n) | O(n log n)")
    # Isolated bare assignment without context is rejected
    assert not is_usable_answer_sentence("x = 5")

    ev = select_explanatory_evidence("Eigenvalues and Eigenvectors", pages, max_results=2)
    assert ev
    assert ev[0]["section_heading"] == "Eigenvalues and Eigenvectors"
    assert ev[0]["page_number"] == 1
    assert ev[0]["source_pages"] == [1]
    assert "det(A - lambda * I) = 0" in ev[0]["cleaned_excerpt"]


def test_scanned_pdf_and_missing_evidence_handling(tmp_path):
    pdf_path = tmp_path / "empty_scanned.pdf"
    doc = pymupdf.open()
    doc.new_page(width=200, height=200)
    doc.save(str(pdf_path))
    doc.close()

    res = extract_pdf_pages(str(pdf_path))
    assert res.extraction_status == "partial"
    assert res.pages[0]["text_content"] == ""

    # Missing evidence returns empty rather than unrelated section
    pages = [
        {
            "document_id": 9,
            "document_title": "notes.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": "Paging:\nPaging divides logical memory into fixed-size pages.",
        }
    ]
    assert select_explanatory_evidence("Quantum Teleportation", pages) == []


def test_generalized_heading_collision_pairs():
    """Verify generic category nouns (Law, Theorem, System, Algorithm) do not cross-leak."""
    pairs = [
        (
            "Newton's Second Law",
            "Newton's Second Law:\nNet force equals mass times acceleration: F = m * a.\n\n"
            "Laws of Thermodynamics:\nThe first law expresses energy conservation as Delta U = Q - W.",
            "F = m * a",
            "Delta U",
        ),
        (
            "Ohm's Law",
            "Ohm's Law:\nVoltage across an ohmic conductor is proportional to current: V = I * R.\n\n"
            "Kirchhoff's Laws:\nKirchhoff's current law states that the sum of currents entering a junction equals zero.",
            "V = I * R",
            "junction",
        ),
        (
            "Bayes Theorem",
            "Bayes Theorem:\nConditional probability satisfies P(A|B) = P(B|A) * P(A) / P(B).\n\n"
            "Master Theorem:\nRecurrence T(n) = 2 * T(n / 2) + n resolves to Theta(n log n).",
            "P(A|B)",
            "Theta(n log n)",
        ),
        (
            "Operating System",
            "Operating System:\nAn operating system manages hardware resources, scheduling, and virtual memory.\n\n"
            "Number System:\nBinary and hexadecimal number systems represent integers in base 2 and base 16.",
            "hardware resources",
            "hexadecimal",
        ),
        (
            "Sorting Algorithms",
            "Sorting Algorithms:\nMerge sort recursively divides an array and merges sorted halves in O(n log n) time.\n\n"
            "Scheduling Algorithms:\nRound Robin assigns a fixed time quantum to each ready process.",
            "Merge sort",
            "Round Robin",
        ),
    ]
    for idx, (topic, text, must_have, must_not_have) in enumerate(pairs, start=100):
        pages = [
            {
                "document_id": idx,
                "document_title": f"pair_{idx}.pdf",
                "category": "notes",
                "page_number": 1,
                "text_content": text,
            }
        ]
        ev = select_explanatory_evidence(topic, pages, max_results=3)
        assert ev, f"Expected evidence for {topic}"
        joined = " ".join(e["excerpt"] for e in ev)
        assert must_have in joined
        assert must_not_have not in joined


def test_damaged_pdf_rejects_clipped_fragments_and_keeps_complete_sentences():
    pages = [
        {
            "document_id": 200,
            "document_title": "damaged.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": (
                "Normalization:\n"
                "First Normal Form (1NF) requires all attribute values to be atomic.\n"
                "Boyce-Codd Normal Form (BCNF) requires that for every functional dependency X -> Y, X must be a superk\n"
                "Third Normal Form (3NF) eliminates transitive dependencies on candidate keys.\n"
            ),
        }
    ]
    ev = select_explanatory_evidence("Normalization", pages, max_results=2, max_sentences=5)
    assert ev
    ex = ev[0]["excerpt"]
    assert "First Normal Form (1NF)" in ex
    assert "Third Normal Form (3NF)" in ex
    assert "superk" not in ex


def test_comparative_table_role_and_bounded_source_offsets():
    raw_page = (
        "CS202 Data Structures — Lecture Notes\n"
        "AVL Trees:\n"
        "An AVL tree is a self-balancing binary search tree with O(log n) lookup height.\n\n"
        "Hash Tables:\n"
        "A hash table maps keys to buckets using a hash function for O(1) average lookup.\n\n"
        "Table: Complexity Comparison\n"
        "Structure | Average | Worst\n"
        "AVL Tree | O(log n) | O(log n)\n"
        "Hash Table | O(1) | O(n)\n"
        "Department of Computer Science | Page 1 of 1"
    )
    pages = [
        {
            "document_id": 201,
            "document_title": "ds.pdf",
            "category": "notes",
            "page_number": 1,
            "text_content": raw_page,
        }
    ]
    ev = select_explanatory_evidence("AVL Trees", pages, max_results=3)
    assert ev
    assert ev[0]["evidence_role"] == "direct_explanatory"
    assert "Department of Computer Science" not in ev[0]["original_excerpt"]
    assert "Hash Table" not in ev[0]["original_excerpt"]
    # Verify char_start / char_end match raw_page slice cleanly
    s_idx, e_idx = ev[0]["char_start"], ev[0]["char_end"]
    assert raw_page[s_idx:e_idx].strip() == ev[0]["original_excerpt"]
    if len(ev) > 1 and ev[1]["section_heading"] and ev[1]["section_heading"].startswith("Table"):
        assert ev[1]["evidence_role"] == "supporting_comparative"
        assert "Department of Computer Science" not in ev[1]["original_excerpt"]
