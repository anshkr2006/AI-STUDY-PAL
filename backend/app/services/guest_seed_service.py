"""Idempotent synthetic workspace seeding for temporary Guest Demo sessions."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from flask import current_app

from app.extensions import db
from app.models.document import DocumentPage, StudyDocument
from app.models.mistake import MistakeOccurrence, MistakeRecord
from app.models.planner import StudyPlan, StudyPlanTask
from app.models.pyq import PyqAnalysis, PyqQuestion
from app.models.quiz import QuizQuestionBank
from app.models.revision import RevisionCard
from app.models.subject import Subject
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic
from app.models.user import User


def _write_synthetic_pdf(user_id: int, stored_filename: str, lines: list[str]) -> tuple[int, int]:
    """Create a valid, self-contained synthetic PDF in the guest's isolated storage."""
    import os
    import tempfile
    import pymupdf as fitz
    from app.services.storage_service import active_storage_backend, store_document_from_local_file

    doc = fitz.open()
    page = doc.new_page()
    y = 56
    for line in lines:
        if y > 760:
            page = doc.new_page()
            y = 56
        page.insert_text((44, y), line, fontsize=10.5)
        y += 16
    pdf_bytes = doc.tobytes()
    page_count = len(doc)
    doc.close()

    if active_storage_backend() == "local":
        root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        user_dir = root / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        (user_dir / stored_filename).write_bytes(pdf_bytes)
    else:
        fd, tmp_path = tempfile.mkstemp(prefix="asp_guest_", suffix=".pdf")
        os.close(fd)
        try:
            Path(tmp_path).write_bytes(pdf_bytes)
            store_document_from_local_file(user_id, stored_filename, tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    return len(pdf_bytes), page_count


_DEMO_SUBJECTS = [
    {
        "name": "Operating Systems",
        "code": "OS-301",
        "description": "Sample Demo course covering Process Scheduling, Deadlocks, and Virtual Memory.",
        "syllabus_lines": [
            "Operating Systems (OS-301) — Sample Demo Syllabus",
            "Unit 1: Process Management & CPU Scheduling",
            "Process states, PCB, FCFS, SJF, Round Robin scheduling and context switching.",
            "Unit 2: Synchronization & Deadlocks",
            "Mutex vs Semaphore, Peterson solution, Banker's algorithm, deadlock prevention and recovery.",
            "Unit 3: Memory Management & Virtual Memory",
            "Paging, Page Table, Segmentation, TLB, Demand Paging, Page Faults, and Thrashing.",
        ],
        "notes_lines": [
            "Operating Systems — Sample Demo Lecture Notes",
            "1. CPU Scheduling & Round Robin:",
            "Round Robin assigns a fixed time quantum to each ready process in cyclic order to ensure fair time-sharing and low response time.",
            "2. Mutex vs Semaphore:",
            "A Mutex is a locking mechanism with strict ownership where only the acquiring thread can release the lock.",
            "A Semaphore is a signaling mechanism using wait and signal operations that supports counting access to shared resources.",
            "3. Deadlocks & Banker's Algorithm:",
            "Deadlock occurs when mutual exclusion, hold and wait, no preemption, and circular wait hold simultaneously.",
            "Banker's algorithm checks whether allocating resources leaves the system in a safe execution sequence.",
            "4. Paging & Virtual Memory:",
            "Paging divides physical memory into fixed-size frames and logical memory into equal-sized pages to eliminate external fragmentation.",
            "A Translation Lookaside Buffer (TLB) caches recent page-table entries to accelerate virtual-to-physical address translation.",
        ],
        "pyq_lines": [
            "Operating Systems — Sample Demo Past Paper (2025)",
            "Q1. Explain Round Robin CPU scheduling with time quantum trade-offs. [5 Marks]",
            "Q2. Differentiate between Mutex and Semaphore with synchronization examples. [5 Marks]",
            "Q3. Explain Paging and TLB address translation OR explain Deadlock conditions and Banker's Algorithm. [10 Marks]",
        ],
        "topics": [
            ("Unit 1: Process Management", "CPU Scheduling & Round Robin", "fully_covered", 92.0, 2),
            ("Unit 2: Synchronization & Deadlocks", "Mutex vs Semaphore", "fully_covered", 88.0, 2),
            ("Unit 2: Synchronization & Deadlocks", "Banker's Algorithm", "partially_covered", 64.0, 3),
            ("Unit 3: Memory Management", "Paging & TLB", "fully_covered", 90.0, 3),
            ("Unit 3: Memory Management", "Thrashing & Working Set", "missing", 15.0, 1),
        ],
        "pyqs": [
            ("Explain Round Robin CPU scheduling and time quantum selection.", "CPU Scheduling & Round Robin", "2025", 5, 2, "high"),
            ("Differentiate Mutex and Semaphore in process synchronization.", "Mutex vs Semaphore", "2025", 5, 2, "high"),
            ("Explain Paging and TLB translation OR explain Banker's Algorithm.", "Paging & TLB", "2024", 10, 3, "high"),
        ],
        "mcqs": [
            (
                "CPU Scheduling & Round Robin",
                "Which scheduling algorithm assigns a fixed time quantum to each process in cyclic order?",
                ["First-Come First-Served", "Round Robin", "Shortest Job First", "Priority Non-Preemptive"],
                1,
                "Round Robin cycles through ready processes using a fixed time quantum.",
                "easy",
            ),
            (
                "Mutex vs Semaphore",
                "Which synchronization primitive enforces strict lock ownership by the acquiring thread?",
                ["Counting Semaphore", "Mutex", "Spin-barrier", "Condition queue"],
                1,
                "A Mutex enforces ownership so only the locking thread unlocks it.",
                "medium",
            ),
            (
                "Paging & TLB",
                "What hardware structure caches recent virtual-to-physical page translations?",
                ["Segment Limit Register", "Translation Lookaside Buffer (TLB)", "Interrupt Vector Table", "DMA Controller"],
                1,
                "The TLB caches recent page-table entries for fast address translation.",
                "medium",
            ),
        ],
        "flashcards": [
            ("Mutex vs Semaphore", "How does a Mutex differ from a Semaphore?", "Mutex is an ownership-based lock; Semaphore is a signaling counter (wait/signal)."),
            ("Paging & TLB", "Why does Paging eliminate external fragmentation?", "Physical memory is divided into fixed-size frames matching logical page size."),
        ],
        "mistake": (
            "Banker's Algorithm",
            "Which four Coffman conditions must hold simultaneously for deadlock?",
            "Missed 'No Preemption' in sample review.",
            "Mutual exclusion, Hold and wait, No preemption, and Circular wait.",
        ),
    },
    {
        "name": "DBMS",
        "code": "DBMS-302",
        "description": "Sample Demo course covering Normalization, Indexing, and Transactions.",
        "syllabus_lines": [
            "Database Management Systems (DBMS-302) — Sample Demo Syllabus",
            "Unit 1: Relational Model & Normalization",
            "1NF, 2NF, 3NF, BCNF, functional dependencies, and lossless join decomposition.",
            "Unit 2: Indexing & Query Processing",
            "B+ Trees, hash indexing, and query execution plans.",
            "Unit 3: Transactions & Concurrency Control",
            "ACID properties, conflict serializability, and Two-Phase Locking (2PL).",
        ],
        "notes_lines": [
            "DBMS — Sample Demo Lecture Notes",
            "1. Normalization (3NF and BCNF):",
            "A relation is in BCNF if for every non-trivial functional dependency X -> Y, X is a superkey.",
            "Third Normal Form (3NF) removes transitive dependencies of non-prime attributes on candidate keys.",
            "2. B+ Tree Indexing:",
            "A B+ Tree stores all actual data pointers in linked leaf nodes, supporting fast range scans and balanced logarithmic lookup.",
            "3. ACID Transactions & Two-Phase Locking:",
            "ACID stands for Atomicity, Consistency, Isolation, and Durability.",
            "Two-Phase Locking (2PL) uses a growing phase to acquire locks and a shrinking phase to release locks, guaranteeing conflict serializability.",
        ],
        "pyq_lines": [
            "DBMS — Sample Demo Past Paper (2025)",
            "Q1. Compare 3NF and BCNF with an example of transitive dependency. [5 Marks]",
            "Q2. Explain B+ Tree structure and why leaf nodes are linked. [5 Marks]",
            "Q3. Explain ACID properties OR explain Two-Phase Locking (2PL). [10 Marks]",
        ],
        "topics": [
            ("Unit 1: Normalization", "3NF & BCNF", "fully_covered", 90.0, 2),
            ("Unit 2: Indexing", "B+ Tree Indexing", "fully_covered", 86.0, 2),
            ("Unit 3: Transactions", "ACID & Two-Phase Locking", "partially_covered", 70.0, 2),
            ("Unit 3: Transactions", "Deadlock Prevention in DBMS", "missing", 20.0, 1),
        ],
        "pyqs": [
            ("Compare 3NF and BCNF with functional dependencies.", "3NF & BCNF", "2025", 5, 2, "high"),
            ("Explain why B+ Tree leaf nodes are linked for range queries.", "B+ Tree Indexing", "2024", 5, 2, "medium"),
        ],
        "mcqs": [
            (
                "3NF & BCNF",
                "In Boyce-Codd Normal Form (BCNF), for every non-trivial functional dependency X -> Y, what must X be?",
                ["A foreign key", "A superkey", "A non-prime attribute", "A composite index"],
                1,
                "BCNF requires the determinant X of every non-trivial functional dependency to be a superkey.",
                "medium",
            ),
            (
                "B+ Tree Indexing",
                "Where are data record pointers stored in a standard B+ Tree index?",
                ["Only in the root node", "Only in leaf nodes", "Evenly across internal nodes", "Outside the tree in a heap"],
                1,
                "B+ Trees keep keys in internal nodes and all data pointers in linked leaf nodes.",
                "easy",
            ),
        ],
        "flashcards": [
            ("ACID & Two-Phase Locking", "What are the two phases of 2PL?", "Growing phase (acquire locks, no releases) and Shrinking phase (release locks, no new acquisitions)."),
        ],
        "mistake": None,
    },
    {
        "name": "Computer Networks",
        "code": "CN-303",
        "description": "Sample Demo course covering TCP/UDP, Routing, and Application Protocols.",
        "syllabus_lines": [
            "Computer Networks (CN-303) — Sample Demo Syllabus",
            "Unit 1: Transport Layer",
            "TCP 3-way handshake, flow control, congestion control, and UDP connectionless datagrams.",
            "Unit 2: Network Layer & Routing",
            "IPv4/IPv6 addressing, CIDR subnetting, Dijkstra link-state routing, and distance vector.",
            "Unit 3: Application Layer",
            "DNS resolution, HTTP persistent connections, and TLS basics.",
        ],
        "notes_lines": [
            "Computer Networks — Sample Demo Lecture Notes",
            "1. TCP vs UDP:",
            "TCP is a connection-oriented, reliable byte-stream protocol using sequence numbers, acknowledgments, and congestion control.",
            "UDP is a connectionless, lightweight datagram protocol with minimal header overhead and no guaranteed delivery.",
            "2. Dijkstra Link-State Routing:",
            "Dijkstra's algorithm computes shortest paths from a source router to all destinations using known link costs.",
            "3. DNS Resolution:",
            "DNS translates human-readable domain names into IP addresses through recursive and iterative resolver queries.",
        ],
        "pyq_lines": [
            "Computer Networks — Sample Demo Past Paper (2025)",
            "Q1. Compare TCP and UDP protocols with header overhead and reliability. [5 Marks]",
            "Q2. Trace Dijkstra's shortest-path routing algorithm on a weighted graph. [10 Marks]",
        ],
        "topics": [
            ("Unit 1: Transport Layer", "TCP vs UDP", "fully_covered", 94.0, 2),
            ("Unit 2: Network Layer", "Dijkstra Link-State Routing", "partially_covered", 68.0, 2),
            ("Unit 3: Application Layer", "DNS Resolution", "partially_covered", 62.0, 1),
        ],
        "pyqs": [
            ("Compare TCP and UDP reliability and header overhead.", "TCP vs UDP", "2025", 5, 2, "high"),
            ("Explain Dijkstra's link-state shortest path routing.", "Dijkstra Link-State Routing", "2024", 10, 2, "high"),
        ],
        "mcqs": [
            (
                "TCP vs UDP",
                "Which transport protocol provides connectionless delivery with minimal header overhead?",
                ["TCP", "UDP", "SCTP", "HTTP/2"],
                1,
                "UDP is connectionless and avoids handshake/retransmission overhead.",
                "easy",
            ),
            (
                "Dijkstra Link-State Routing",
                "Which routing approach uses Dijkstra's algorithm to compute shortest paths from global topology?",
                ["Distance Vector Routing", "Link-State Routing", "Flooding", "ARP Broadcast"],
                1,
                "Link-state routing (e.g., OSPF) runs Dijkstra's algorithm on the link-state database.",
                "medium",
            ),
        ],
        "flashcards": [
            ("TCP vs UDP", "When is UDP preferred over TCP?", "Real-time audio/video streaming, DNS lookups, and low-latency gaming where speed matters over retransmission."),
        ],
        "mistake": (
            "DNS Resolution",
            "What is the primary difference between recursive and iterative DNS queries?",
            "Confused authoritative server role in sample review.",
            "In recursive queries the resolver obtains the final IP on behalf of the client; in iterative queries each server returns the next referral.",
        ),
    },
]


def seed_guest_workspace(user: User) -> None:
    """Populate an isolated Guest Demo workspace with 3 synthetic subjects idempotently."""
    if not user or not getattr(user, "is_guest", False):
        raise ValueError("seed_guest_workspace requires a guest user.")
    if Subject.query.filter_by(user_id=user.id).count() > 0:
        return

    now = datetime.now(timezone.utc)
    today = date.today()
    first_subject_id = None

    for s_idx, spec in enumerate(_DEMO_SUBJECTS):
        subject = Subject(
            user_id=user.id,
            name=spec["name"],
            subject_code=spec["code"],
            description=spec["description"],
        )
        db.session.add(subject)
        db.session.flush()
        if first_subject_id is None:
            first_subject_id = subject.id

        # 1. Synthetic PDFs (syllabus, notes, pyq)
        syl_fn = f"demo_syl_{uuid4().hex[:10]}.pdf"
        syl_size, syl_pages = _write_synthetic_pdf(user.id, syl_fn, spec["syllabus_lines"])
        syl_doc = StudyDocument(
            user_id=user.id,
            subject_id=subject.id,
            title=f"{spec['name']} Syllabus (Sample Demo)",
            original_filename=f"{spec['code']}_Syllabus.pdf",
            stored_filename=syl_fn,
            category="syllabus",
            file_size=syl_size,
            page_count=syl_pages,
            extraction_status="completed",
        )
        db.session.add(syl_doc)

        notes_fn = f"demo_notes_{uuid4().hex[:10]}.pdf"
        notes_size, notes_pages = _write_synthetic_pdf(user.id, notes_fn, spec["notes_lines"])
        notes_doc = StudyDocument(
            user_id=user.id,
            subject_id=subject.id,
            title=f"{spec['name']} Lecture Notes (Sample Demo)",
            original_filename=f"{spec['code']}_Notes.pdf",
            stored_filename=notes_fn,
            category="notes",
            file_size=notes_size,
            page_count=notes_pages,
            extraction_status="completed",
        )
        db.session.add(notes_doc)

        pyq_fn = f"demo_pyq_{uuid4().hex[:10]}.pdf"
        pyq_size, pyq_pages = _write_synthetic_pdf(user.id, pyq_fn, spec["pyq_lines"])
        pyq_doc = StudyDocument(
            user_id=user.id,
            subject_id=subject.id,
            title=f"{spec['name']} PYQ 2025 (Sample Demo)",
            original_filename=f"{spec['code']}_PYQ_2025.pdf",
            stored_filename=pyq_fn,
            category="pyq",
            file_size=pyq_size,
            page_count=pyq_pages,
            extraction_status="completed",
        )
        db.session.add(pyq_doc)
        db.session.flush()

        for doc_obj, lines in (
            (syl_doc, spec["syllabus_lines"]),
            (notes_doc, spec["notes_lines"]),
            (pyq_doc, spec["pyq_lines"]),
        ):
            page_text = "\n".join(lines)
            db.session.add(
                DocumentPage(
                    document_id=doc_obj.id,
                    page_number=1,
                    text_content=page_text,
                    char_count=len(page_text),
                )
            )

        # 2. Seeded Syllabus Analysis
        topics = spec["topics"]
        fully = sum(1 for t in topics if t[2] == "fully_covered")
        partial = sum(1 for t in topics if t[2] == "partially_covered")
        missing = sum(1 for t in topics if t[2] == "missing")
        overall = round(sum(t[3] for t in topics) / max(1, len(topics)), 1)
        sa = SyllabusAnalysis(
            user_id=user.id,
            subject_id=subject.id,
            syllabus_document_id=syl_doc.id,
            note_document_ids=[notes_doc.id],
            total_topics=len(topics),
            covered_count=fully,
            partial_count=partial,
            missing_count=missing,
            overall_coverage=overall,
        )
        db.session.add(sa)
        db.session.flush()

        for t_idx, (unit, tname, status, cov, _pfreq) in enumerate(topics, start=1):
            db.session.add(
                SyllabusTopic(
                    analysis_id=sa.id,
                    unit_name=unit,
                    unit_order=t_idx,
                    topic_name=tname,
                    status=status,
                    coverage_score=cov,
                    matched_references=[
                        {
                            "document_id": notes_doc.id,
                            "document_title": notes_doc.title,
                            "page_number": 1,
                            "snippet": f"Sample Demo note evidence for {tname}.",
                        }
                    ]
                    if status != "missing"
                    else [],
                    recommendation="Sample Demo: focus on missing concepts." if status != "fully_covered" else None,
                )
            )

        # 3. Seeded PYQ Analysis
        pa = PyqAnalysis(
            user_id=user.id,
            subject_id=subject.id,
            document_ids=[pyq_doc.id],
            total_questions=len(spec["pyqs"]),
            repeated_groups_count=1,
        )
        db.session.add(pa)
        db.session.flush()
        for q_idx, (q_text, c_topic, yr, marks, _freq, _imp) in enumerate(spec["pyqs"], start=1):
            db.session.add(
                PyqQuestion(
                    analysis_id=pa.id,
                    document_id=pyq_doc.id,
                    document_title=pyq_doc.title,
                    page_number=1,
                    question_text=q_text,
                    topic_name=c_topic,
                    exam_year=int(yr),
                    marks=float(marks),
                    repeat_group_id=1 if q_idx == 1 else None,
                )
            )

        # 4. Grounded MCQs
        for topic_name, q_text, opts, c_idx, expl, diff in spec["mcqs"]:
            db.session.add(
                QuizQuestionBank(
                    user_id=user.id,
                    subject_id=subject.id,
                    topic_name=topic_name,
                    difficulty=diff,
                    question_text=q_text,
                    options=opts,
                    correct_index=c_idx,
                    explanation=expl,
                    source_reference={"document_title": notes_doc.title, "page_number": 1},
                    is_ai_generated=False,
                )
            )

        # 5. Smart Revision Flashcards
        for topic_name, front, back in spec["flashcards"]:
            db.session.add(
                RevisionCard(
                    user_id=user.id,
                    subject_id=subject.id,
                    topic_name=topic_name,
                    front_prompt=front,
                    back_answer=back,
                    source_reference={"document_title": notes_doc.title, "page_number": 1},
                    next_review_date=today,
                    ease_factor=2.5,
                    interval_days=1,
                    repetitions=0,
                )
            )

        # 6. Sample Mistake Record (explicitly labeled as seeded sample)
        if spec["mistake"] is not None:
            m_topic, m_q, m_wrong, m_correct = spec["mistake"]
            m_rec = MistakeRecord(
                user_id=user.id,
                subject_id=subject.id,
                canonical_topic=m_topic,
                fingerprint=f"demo-{s_idx}-{uuid4().hex[:8]}",
                question_text=f"[Sample Demo] {m_q}",
                options=[m_wrong, m_correct, "Option C", "Option D"],
                correct_index=1,
                correct_answer_text=m_correct,
                explanation="Seeded sample mistake to demonstrate Mistake Notebook tracking and retry.",
                source_reference={"document_title": notes_doc.title, "page_number": 1},
                last_selected_index=0,
                last_selected_text=m_wrong,
                status="unresolved",
                mistake_count=1,
                first_incorrect_at=now - timedelta(days=1 + s_idx),
                last_incorrect_at=now - timedelta(days=1 + s_idx),
            )
            db.session.add(m_rec)
            db.session.flush()
            db.session.add(
                MistakeOccurrence(
                    mistake_id=m_rec.id,
                    user_id=user.id,
                    occurrence_type="seeded_demo",
                    selected_index=0,
                    selected_text=m_wrong,
                    is_correct=False,
                )
            )

    # 7. Sample Study Plan
    if first_subject_id is not None:
        plan = StudyPlan(
            user_id=user.id,
            title="Sample Demo Study Plan — Operating Systems",
            exam_date=today + timedelta(days=10),
            daily_hours=2.5,
            subject_ids=[first_subject_id],
            survival_mode=False,
        )
        db.session.add(plan)
        db.session.flush()

        for offset, (t_title, _task_type, mins, done) in enumerate(
            [
                ("Review CPU Scheduling & Round Robin (Sample Demo)", "learn", 45, True),
                ("Practice Mutex vs Semaphore MCQs (Sample Demo)", "quiz", 30, False),
                ("Revise Paging & TLB Flashcards (Sample Demo)", "revise", 25, False),
                ("Cover Thrashing & Working Set Gap (Sample Demo)", "learn", 40, False),
            ]
        ):
            db.session.add(
                StudyPlanTask(
                    plan_id=plan.id,
                    subject_id=first_subject_id,
                    topic_name=t_title.split("(")[0].strip(),
                    scheduled_date=today + timedelta(days=offset),
                    schedule_order=offset + 1,
                    duration_hours=round(mins / 60.0, 2),
                    priority_score=round(0.9 - offset * 0.1, 2),
                    priority_reason="Sample Demo study schedule task",
                    status="completed" if done else "pending",
                    completed_at=now if done else None,
                )
            )

    db.session.commit()
