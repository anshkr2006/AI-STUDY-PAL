"""Standalone demo data seeder for populated UI screenshots (does not modify app code)."""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone

from dotenv import load_dotenv

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.getcwd() if os.path.isdir(os.path.join(os.getcwd(), "app")) else os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
load_dotenv(os.path.join(BACKEND_DIR, ".env"))

import pymupdf  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.document import DocumentPage, StudyDocument  # noqa: E402
from app.models.planner import StudyPlan, StudyPlanTask  # noqa: E402
from app.models.prerequisite import TopicPrerequisite  # noqa: E402
from app.models.pyq import PyqAnalysis, PyqQuestion  # noqa: E402
from app.models.quiz import QuizAttempt, QuizQuestionBank, QuizResponse  # noqa: E402
from app.models.revision import RevisionCard  # noqa: E402
from app.models.subject import Subject  # noqa: E402
from app.models.syllabus_analysis import SyllabusAnalysis, SyllabusTopic  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.viva import VivaSession, VivaTurn  # noqa: E402

DEMO_EMAIL = "demo_showcase@example.com"
DEMO_PASSWORD = "DemoUser123!"


def _make_pdf_bytes(title: str, lines: list[str]) -> bytes:
    """Generate a sample PDF using reportlab if installed, else PyMuPDF."""
    try:
        from io import BytesIO
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=letter)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(54, 740, title)
        c.setFont("Helvetica", 11)
        y = 710
        for ln in lines:
            c.drawString(54, y, ln[:95])
            y -= 18
        c.save()
        return buf.getvalue()
    except ImportError:
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((54, 64), f"{title}\n\n" + "\n".join(lines))
        raw = doc.tobytes()
        doc.close()
        return raw


def seed() -> None:
    app = create_app()
    with app.app_context():
        user = User.query.filter_by(email=DEMO_EMAIL).first()
        if user is not None:
            db.session.delete(user)
            db.session.commit()

        user = User(
            name="Aarav Sharma",
            email=DEMO_EMAIL,
            password=DEMO_PASSWORD,
        )
        user.default_daily_hours = 3.0
        user.default_quiz_difficulty = "medium"
        user.external_ai_consent = False
        db.session.add(user)
        db.session.flush()

        # 1. Three Subjects
        s1 = Subject(
            user_id=user.id,
            name="Digital Electronics & Computer Architecture",
            subject_code="ECL255",
            semester="Sem III",
            description="Number systems, K-maps, combinational/sequential logic, 8085 microprocessor, and FSMs.",
        )
        s2 = Subject(
            user_id=user.id,
            name="Database Management Systems",
            subject_code="CS401",
            semester="Sem IV",
            description="Relational algebra, ER modeling, normalization (BCNF), B+ trees, and concurrency control.",
        )
        s3 = Subject(
            user_id=user.id,
            name="Operating Systems",
            subject_code="CS402",
            semester="Sem IV",
            description="CPU scheduling, deadlocks, virtual memory paging, and file systems.",
        )
        db.session.add_all([s1, s2, s3])
        db.session.flush()

        # 2. Sample PDFs on disk + DB
        upload_dir = os.path.join(BACKEND_DIR, "instance", "uploads")
        os.makedirs(upload_dir, exist_ok=True)

        docs_spec = [
            (
                "DECA Syllabus 2025",
                "syllabus",
                s1.id,
                [
                    "Unit 1: Introduction to Digital Electronics - Binary, BCD, Excess-3, Gray code.",
                    "Unit 2: Minimization Techniques - Boolean Algebra, 4-variable K-maps.",
                    "Unit 5: Microprocessor Design - SRAM, DRAM, Cache Memory, Virtual Memory.",
                ],
            ),
            (
                "Memory & Logic Lecture Notes",
                "notes",
                s1.id,
                [
                    "Static RAM uses bistable flip-flops for fast cache storage without periodic refresh.",
                    "Dynamic RAM stores bits as capacitor charge and requires periodic refresh cycles.",
                    "Cache memory bridges CPU speed and main memory latency using spatial locality.",
                ],
            ),
            (
                "DECA Past Exam Paper 2025",
                "pyq",
                s1.id,
                [
                    "Q1. Convert decimal 45 to binary, BCD and Gray code. [5 marks]",
                    "Q2. Simplify F(A,B,C,D) using a four-variable K-map. [5 marks]",
                    "Q3. Differentiate SRAM and DRAM and explain Cache Memory. [5 marks]",
                ],
            ),
        ]

        created_docs = []
        for title, cat, subj_id, lines in docs_spec:
            raw = _make_pdf_bytes(title, lines)
            stored_name = f"{uuid.uuid4().hex}.pdf"
            with open(os.path.join(upload_dir, stored_name), "wb") as f:
                f.write(raw)
            content = "\n".join(lines)
            doc = StudyDocument(
                user_id=user.id,
                subject_id=subj_id,
                title=title,
                original_filename=f"{title.replace(' ', '_')}.pdf",
                stored_filename=stored_name,
                category=cat,
                file_size=len(raw),
                page_count=1,
                extraction_status="completed",
            )
            db.session.add(doc)
            db.session.flush()
            db.session.add(
                DocumentPage(
                    document_id=doc.id,
                    page_number=1,
                    text_content=content,
                    char_count=len(content),
                )
            )
            created_docs.append(doc)

        # 3. Syllabus Analysis
        syl = SyllabusAnalysis(
            user_id=user.id,
            subject_id=s1.id,
            syllabus_document_id=created_docs[0].id,
            note_document_ids=[created_docs[1].id],
            overall_coverage=68.5,
            covered_count=3,
            partial_count=1,
            missing_count=1,
            total_topics=5,
            method_used="tfidf+keyword",
        )
        db.session.add(syl)
        db.session.flush()
        for idx, (unit, topic, status, score) in enumerate(
            [
                ("Unit 1: Digital Electronics", "Gray & BCD Codes", "covered", 0.86),
                ("Unit 2: Minimization", "4-Variable K-maps", "partial", 0.38),
                ("Unit 5: Memory", "SRAM vs DRAM", "covered", 0.91),
                ("Unit 5: Memory", "Cache Memory", "covered", 0.88),
                ("Unit 6: FSM Design", "Mealy State Machine", "missing", 0.08),
            ],
            start=1,
        ):
            db.session.add(
                SyllabusTopic(
                    analysis_id=syl.id,
                    unit_name=unit,
                    unit_order=idx,
                    topic_name=topic,
                    status=status,
                    coverage_score=score,
                    matched_references=[{"document_title": created_docs[1].title, "page_number": 1, "score": score}]
                    if score > 0.2
                    else [],
                    recommendation=f"Review {topic} examples." if status != "missing" else f"Study {topic} from textbook.",
                )
            )

        # 4. PYQ Analysis
        pyq_a = PyqAnalysis(
            user_id=user.id,
            subject_id=s1.id,
            document_ids=[created_docs[2].id],
            total_questions=3,
            repeated_groups_count=1,
        )
        db.session.add(pyq_a)
        db.session.flush()
        for q_txt, topic, unit, gid in [
            ("Convert decimal 45 to binary, BCD and Gray code.", "Gray & BCD Codes", "Unit 1", None),
            ("Simplify F(A,B,C,D) using a four-variable K-map.", "4-Variable K-maps", "Unit 2", 1),
            ("Differentiate SRAM and DRAM and explain Cache Memory.", "SRAM vs DRAM", "Unit 5", None),
        ]:
            db.session.add(
                PyqQuestion(
                    analysis_id=pyq_a.id,
                    document_id=created_docs[2].id,
                    document_title=created_docs[2].title,
                    page_number=1,
                    exam_year=2025,
                    marks=5.0,
                    question_text=q_txt,
                    topic_name=topic,
                    unit_name=unit,
                    repeat_group_id=gid,
                )
            )

        # 5. Prerequisites + 2 Quiz Attempts (1 weak, 1 strong)
        db.session.add(
            TopicPrerequisite(
                user_id=user.id,
                subject_id=s1.id,
                topic_name="4-Variable K-maps",
                prerequisite_topic="Boolean Algebra",
            )
        )

        q1 = QuizQuestionBank(
            user_id=user.id,
            subject_id=s1.id,
            topic_name="4-Variable K-maps",
            difficulty="medium",
            question_text="How many cells are in a 4-variable Karnaugh map?",
            options=["8", "12", "16", "32"],
            correct_index=2,
            explanation="A 4-variable K-map has 2^4 = 16 minterm cells.",
            is_ai_generated=False,
        )
        q2 = QuizQuestionBank(
            user_id=user.id,
            subject_id=s1.id,
            topic_name="SRAM vs DRAM",
            difficulty="easy",
            question_text="Which memory type requires periodic refresh cycles?",
            options=["SRAM", "DRAM", "ROM", "PROM"],
            correct_index=1,
            explanation="DRAM stores bits in capacitors that leak charge and require refresh.",
            is_ai_generated=False,
        )
        db.session.add_all([q1, q2])
        db.session.flush()

        att1 = QuizAttempt(
            user_id=user.id,
            subject_id=s1.id,
            topic_name="4-Variable K-maps",
            difficulty="medium",
            total_questions=5,
            correct_count=2,
            score_percent=40.0,
            time_limit_seconds=300,
            status="submitted",
            submitted_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        att2 = QuizAttempt(
            user_id=user.id,
            subject_id=s1.id,
            topic_name="SRAM vs DRAM",
            difficulty="easy",
            total_questions=5,
            correct_count=4,
            score_percent=80.0,
            time_limit_seconds=300,
            status="submitted",
            submitted_at=datetime.now(timezone.utc),
        )
        db.session.add_all([att1, att2])
        db.session.flush()
        db.session.add(
            QuizResponse(
                attempt_id=att1.id,
                question_id=q1.id,
                selected_index=0,
                is_correct=False,
            )
        )
        db.session.add(
            QuizResponse(
                attempt_id=att2.id,
                question_id=q2.id,
                selected_index=1,
                is_correct=True,
            )
        )

        # 6. Study Plan + Tasks
        plan = StudyPlan(
            user_id=user.id,
            title="DECA End-Sem Exam Plan",
            exam_date=date.today() + timedelta(days=12),
            daily_hours=3.0,
            target_marks=90,
            subject_ids=[s1.id],
            survival_mode=False,
        )
        db.session.add(plan)
        db.session.flush()
        for offset, topic, hrs, status, reason in [
            (0, "Boolean Algebra (Prerequisite)", 1.0, "completed", "Weak prerequisite for K-maps"),
            (0, "4-Variable K-maps", 1.5, "pending", "High PYQ frequency (4x asked)"),
            (1, "Mealy State Machine", 1.5, "pending", "Missing from lecture notes"),
        ]:
            db.session.add(
                StudyPlanTask(
                    plan_id=plan.id,
                    subject_id=s1.id,
                    topic_name=topic,
                    scheduled_date=date.today() + timedelta(days=offset),
                    duration_hours=hrs,
                    priority_score=90.0 - offset * 10,
                    status=status,
                    priority_reason=reason,
                )
            )

        # 7. Viva Session + Turn
        viva = VivaSession(
            user_id=user.id,
            subject_id=s1.id,
            topic_name="SRAM vs DRAM",
            difficulty="medium",
            status="in_progress",
            overall_score=8.5,
            clarity_assessment="Strong Clarity",
        )
        db.session.add(viva)
        db.session.flush()
        db.session.add(
            VivaTurn(
                session_id=viva.id,
                turn_number=1,
                question_text="Why does SRAM access data faster than DRAM?",
                reference_answer="SRAM uses 6-transistor flip-flop latches without capacitor refresh overhead.",
                student_answer="SRAM stores bits in flip-flops, so it does not need refresh cycles like DRAM capacitors.",
                score=8.5,
                clarity_label="Strong Clarity",
                feedback="Accurate core mechanism; mention transistor count (6T) for completeness.",
            )
        )

        # 8. 10 SM-2 Revision Cards
        cards = [
            ("Gray Code", "Why is Gray code used in K-maps?", "Adjacent values differ by only 1 bit."),
            ("SRAM", "What storage element does SRAM use?", "Bistable flip-flop latches."),
            ("DRAM", "Why does DRAM need refresh?", "Capacitor charge leaks over time."),
            ("Cache Memory", "What principle makes cache fast?", "Temporal and spatial locality."),
            ("BCNF", "When is a relation in BCNF?", "Every determinant is a superkey."),
            ("Paging", "What eliminates external fragmentation?", "Fixed-size page frames."),
            ("JK Flip-Flop", "What causes race-around?", "J=1, K=1 with clock pulse wider than propagation delay."),
            ("Mealy FSM", "What do Mealy outputs depend on?", "Current state and current inputs."),
            ("Moore FSM", "What do Moore outputs depend on?", "Current state only."),
            ("UV-EPROM", "How is UV-EPROM erased?", "Exposure to ultraviolet light through quartz window."),
        ]
        for i, (topic, front, back) in enumerate(cards):
            db.session.add(
                RevisionCard(
                    user_id=user.id,
                    subject_id=s1.id,
                    topic_name=topic,
                    front_prompt=front,
                    back_answer=back,
                    next_review_date=date.today() if i < 6 else date.today() + timedelta(days=3),
                    interval_days=1 if i < 6 else 3,
                    repetitions=1 if i < 6 else 2,
                )
            )

        db.session.commit()
        print(f"DEMO_SEEDED_OK | email={DEMO_EMAIL} | password={DEMO_PASSWORD}")


if __name__ == "__main__":
    seed()
