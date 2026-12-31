"""Phase 8O.12 regression tests for Guest Demo academic content and all 14 guest workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models.document import StudyDocument
from app.models.mock_exam import MockExamAttempt
from app.models.subject import Subject


@pytest.fixture
def app(tmp_path):
    class GuestFlowConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'guest_flows.db'}"
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        AVATAR_UPLOAD_FOLDER = str(tmp_path / "avatars")
        STORAGE_BACKEND = "local"
        WTF_CSRF_ENABLED = False
        RATELIMIT_ENABLED = False
        MAIL_ENABLED = False
        MAIL_TRANSPORT = "memory"

    flask_app = create_app(GuestFlowConfig)
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _start_guest(client):
    res = client.post("/api/guest/start")
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def test_guest_mock_exam_full_syllabus_all_subjects_and_modes(client, app):
    """Exact reported DBMS Full Syllabus (3 MCQ, 1 Short, 0 Long) and all 3 subjects/5 modes succeed without shortfall."""
    _start_guest(client)
    subj_res = client.get("/api/subjects")
    assert subj_res.status_code == 200
    subjects = {s["name"]: s["id"] for s in subj_res.get_json()["subjects"]}
    assert {"Operating Systems", "DBMS", "Computer Networks"}.issubset(subjects.keys())

    # Exact reported DBMS configuration + all 3 subjects across all 5 modes & 4 difficulties
    for name in ("DBMS", "Operating Systems", "Computer Networks"):
        sid = subjects[name]
        for mode in ("full_syllabus", "university_pattern", "weakness_based", "survival_mock", "custom"):
            prev = client.post(
                "/api/mock-exams/preview",
                json={
                    "subject_id": sid,
                    "mode": mode,
                    "duration_minutes": 30,
                    "difficulty": "mixed",
                    "mcq_count": 3,
                    "short_count": 1,
                    "long_count": 0,
                },
            )
            assert prev.status_code == 200, f"{name}/{mode}: {prev.get_json()}"
            pdata = prev.get_json()["preview"]
            assert pdata["has_shortfall"] is False, f"{name}/{mode} had shortfall: {pdata}"
            assert pdata["available"]["mcq"] == 3
            assert pdata["available"]["short"] == 1
            assert pdata["available"]["total"] == 4

        for diff in ("easy", "medium", "hard", "mixed"):
            prev_d = client.post(
                "/api/mock-exams/preview",
                json={
                    "subject_id": sid,
                    "mode": "full_syllabus",
                    "duration_minutes": 30,
                    "difficulty": diff,
                    "mcq_count": 3,
                    "short_count": 1,
                    "long_count": 0,
                },
            )
            assert prev_d.status_code == 200, f"{name}/{diff}: {prev_d.get_json()}"
            pd = prev_d.get_json()["preview"]
            assert pd["has_shortfall"] is False, f"{name}/{diff} had shortfall: {pd}"
            assert pd["available"]["mcq"] == 3

    # Start, answer, and submit the exact reported DBMS Full Syllabus exam
    start_res = client.post(
        "/api/mock-exams/start",
        json={
            "subject_id": subjects["DBMS"],
            "mode": "full_syllabus",
            "duration_minutes": 30,
            "difficulty": "mixed",
            "mcq_count": 3,
            "short_count": 1,
            "long_count": 0,
        },
    )
    assert start_res.status_code == 201, start_res.get_json()
    detail = start_res.get_json()
    attempt_id = detail["attempt"]["id"]
    assert len(detail["questions"]) == 4

    for q in detail["questions"]:
        patch = (
            {"selected_index": 1}
            if q["question_type"] == "mcq"
            else {"descriptive_text": "BCNF requires every non-trivial functional dependency determinant to be a superkey."}
        )
        ans_res = client.patch(f"/api/mock-exams/attempts/{attempt_id}/responses/{q['id']}", json=patch)
        assert ans_res.status_code == 200

    sub_res = client.post(f"/api/mock-exams/attempts/{attempt_id}/submit")
    assert sub_res.status_code == 200
    assert sub_res.get_json()["attempt"]["status"] == "submitted"


def test_guest_mock_exam_shortfall_does_not_consume_quota_and_confirm_adjusted_works(client, app):
    """Genuine shortfall returns SHORTFALL without consuming guest quota, and confirm_adjusted=True starts cleanly."""
    guest_data = _start_guest(client)
    user_id = guest_data["user"]["id"]
    subj_res = client.get("/api/subjects")
    dbms_id = next(s["id"] for s in subj_res.get_json()["subjects"] if s["name"] == "DBMS")

    # Requesting 15 MCQs triggers genuine shortfall and must NOT create an attempt or consume quota
    fail_res = client.post(
        "/api/mock-exams/start",
        json={
            "subject_id": dbms_id,
            "mode": "full_syllabus",
            "duration_minutes": 30,
            "difficulty": "mixed",
            "mcq_count": 15,
            "short_count": 1,
            "long_count": 0,
            "confirm_adjusted": False,
        },
    )
    assert fail_res.status_code == 400
    assert "SHORTFALL:" in fail_res.get_json()["error"]

    with app.app_context():
        assert MockExamAttempt.query.filter_by(user_id=user_id).count() == 0

    # Preview never consumes quota
    prev_res = client.post(
        "/api/mock-exams/preview",
        json={
            "subject_id": dbms_id,
            "mode": "full_syllabus",
            "duration_minutes": 30,
            "difficulty": "mixed",
            "mcq_count": 15,
            "short_count": 1,
            "long_count": 0,
        },
    )
    assert prev_res.status_code == 200
    assert prev_res.get_json()["preview"]["has_shortfall"] is True

    # Confirm adjusted succeeds
    ok_res = client.post(
        "/api/mock-exams/start",
        json={
            "subject_id": dbms_id,
            "mode": "full_syllabus",
            "duration_minutes": 30,
            "difficulty": "mixed",
            "mcq_count": 15,
            "short_count": 1,
            "long_count": 0,
            "confirm_adjusted": True,
        },
    )
    assert ok_res.status_code == 201, ok_res.get_json()
    assert len(ok_res.get_json()["questions"]) >= 7


def test_guest_complete_academic_experience_and_exit_cleanup(client, app):
    """Verify all 14 Guest Demo flows work end-to-end and Guest Exit cleans up DB records & files."""
    guest_data = _start_guest(client)
    user_id = guest_data["user"]["id"]

    subjects = client.get("/api/subjects").get_json()["subjects"]
    assert len(subjects) == 3
    dbms_id = next(s["id"] for s in subjects if s["name"] == "DBMS")

    # 1-2. Study Materials + PDF preview
    docs = client.get("/api/documents").get_json()["documents"]
    assert len(docs) == 9
    prev_pdf = client.get(f"/api/documents/{docs[0]['id']}/preview")
    assert prev_pdf.status_code == 200
    prev_pdf.close()

    # 3. Syllabus Analyzer
    syl = client.get("/api/syllabus/analyses").get_json()["analyses"]
    assert len(syl) == 3

    # 4. PYQ Analyzer
    pyq = client.get("/api/pyq/analyses").get_json()["analyses"]
    assert len(pyq) == 3

    # 5. Practice & Quizzes
    q_gen = client.post(
        "/api/quizzes/start",
        json={"subject_id": dbms_id, "topic_name": "3NF & BCNF", "difficulty": "medium", "count": 2},
    )
    assert q_gen.status_code in (200, 201), q_gen.get_json()

    # 6. Adaptive Practice
    adap = client.post("/api/adaptive/sessions", json={"subject_id": dbms_id, "question_count": 3})
    assert adap.status_code == 201, adap.get_json()

    # 7. Mistake Notebook
    mistakes = client.get("/api/mistakes").get_json()["mistakes"]
    assert len(mistakes) == 3

    # 8. AI Viva
    viva = client.post("/api/viva/sessions", json={"subject_id": dbms_id, "topic_name": "3NF & BCNF", "question_count": 2})
    assert viva.status_code == 201, viva.get_json()

    # 9. Smart Revision
    rev = client.get("/api/revision/queue")
    assert rev.status_code == 200
    assert len(rev.get_json()["due_today"]) >= 6

    # 10. Study Planner
    plans = client.get("/api/planner/plans")
    assert plans.status_code == 200
    assert len(plans.get_json()["plans"]) >= 1

    # 11. Exam Readiness
    ready = client.get(f"/api/readiness/overview?subject_id={dbms_id}")
    assert ready.status_code == 200

    # 12. AI Mentor (offline grounded)
    mentor = client.post("/api/mentor/conversations", json={"subject_id": dbms_id, "title": "DBMS Demo"})
    assert mentor.status_code == 201, mentor.get_json()
    conv_id = mentor.get_json()["conversation"]["id"]
    msg = client.post(
        f"/api/mentor/conversations/{conv_id}/messages",
        json={"content": "Explain BCNF", "use_external_ai": False},
    )
    assert msg.status_code in (200, 201), msg.get_json()

    # 13. Guest Exit cleans up DB records and files
    with app.app_context():
        upload_dir = Path(app.config["UPLOAD_FOLDER"]) / str(user_id)
        assert upload_dir.exists()

    exit_res = client.post("/api/guest/exit")
    assert exit_res.status_code == 200
    with app.app_context():
        assert Subject.query.filter_by(user_id=user_id).count() == 0
        assert StudyDocument.query.filter_by(user_id=user_id).count() == 0
        assert not upload_dir.exists()


def test_guest_quotas_exclude_seeded_samples_and_allow_three_personal_pyq_pdfs(client):
    """Preloaded samples must not consume interactive quotas; guests can create 1 personal subject and upload/analyze 3 PYQ PDFs."""
    import io
    import pymupdf

    data = _start_guest(client)
    usage = data["guest"]["usage"]
    limits = data["guest"]["limits"]
    assert usage["pyq_analyses_used"] == 0
    assert usage["syllabus_analyses_used"] == 0
    assert usage["study_plans_used"] == 0
    assert usage["revision_cards_used"] == 0
    assert usage["extra_uploads_used"] == 0
    assert limits["pyq_analyses_max"] == 3
    assert limits["extra_uploads_max"] == 3
    assert limits["subjects_max"] == 4

    # 1 personal subject allowed
    subj_res = client.post(
        "/api/subjects",
        json={"name": "Personal PYQ Papers", "subject_code": "MY-PYQ", "description": "Isolated"},
    )
    assert subj_res.status_code == 201, subj_res.get_json()
    personal_sid = subj_res.get_json()["subject"]["id"]

    # 2nd personal subject blocked
    subj_res2 = client.post("/api/subjects", json={"name": "Extra Subject"})
    assert subj_res2.status_code == 403

    # Upload 3 personal PYQ PDFs into personal subject
    uploaded_ids = []
    for idx in range(1, 4):
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), f"Q{idx}. Explain relational algebra and B+ Tree indexing in DBMS. [10 Marks]")
        pdf_bytes = doc.tobytes()
        doc.close()
        up = client.post(
            "/api/documents",
            data={
                "subject_id": str(personal_sid),
                "category": "pyq",
                "title": f"Personal PYQ {idx}",
                "file": (io.BytesIO(pdf_bytes), f"personal_pyq_{idx}.pdf"),
            },
            content_type="multipart/form-data",
        )
        assert up.status_code == 201, up.get_json()
        uploaded_ids.append(up.get_json()["document"]["id"])

    # 4th personal PDF blocked
    up4 = client.post(
        "/api/documents",
        data={
            "subject_id": str(personal_sid),
            "category": "pyq",
            "title": "Personal PYQ 4",
            "file": (io.BytesIO(pdf_bytes), "personal_pyq_4.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert up4.status_code == 403

    # Failed PYQ analysis (empty doc list) must NOT consume quota
    bad_pyq = client.post("/api/pyq/analyze", json={"subject_id": personal_sid, "document_ids": []})
    assert bad_pyq.status_code == 400
    status_after_fail = client.get("/api/guest/status").get_json()["usage"]
    assert status_after_fail["pyq_analyses_used"] == 0

    # Independent PYQ analysis on all 3 personal PDFs without syllabus/notes succeeds
    ok_pyq = client.post(
        "/api/pyq/analyze",
        json={"subject_id": personal_sid, "document_ids": uploaded_ids},
    )
    assert ok_pyq.status_code == 201, ok_pyq.get_json()
    status_after_ok = client.get("/api/guest/status").get_json()["usage"]
    assert status_after_ok["pyq_analyses_used"] == 1
    assert status_after_ok["extra_uploads_used"] == 3


def test_guest_deleting_sample_subject_does_not_unlock_extra_personal_subject_and_three_5mb_pdfs_fit(client):
    """Deleting a sample subject must not allow a 2nd personal subject; 3x ~5 MB personal PDFs fit in 15 MB budget."""
    import io
    import pymupdf

    data = _start_guest(client)
    subs = client.get("/api/subjects").get_json()["subjects"]
    os_id = next(s["id"] for s in subs if s["name"] == "Operating Systems")

    # Delete a sample subject
    del_res = client.delete(f"/api/subjects/{os_id}")
    assert del_res.status_code == 200

    # Create 1 personal subject -> succeeds
    p1 = client.post("/api/subjects", json={"name": "My Personal Subject"})
    assert p1.status_code == 201
    p_sid = p1.get_json()["subject"]["id"]

    # Attempting a 2nd personal subject must STILL be blocked even though total subjects < 4
    p2 = client.post("/api/subjects", json={"name": "Second Personal Subject"})
    assert p2.status_code == 403

    # Upload 3 PDFs of ~4.95 MB each (total ~14.85 MB personal + ~22 KB seeded) -> all 3 fit cleanly!
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Q1. Explain ACID properties. [5 Marks]")
    base_bytes = doc.tobytes()
    doc.close()
    padded_pdf = base_bytes + b"\n%" + (b"A" * (5 * 1024 * 1024 - len(base_bytes) - 128))
    for idx in range(1, 4):
        up = client.post(
            "/api/documents",
            data={
                "subject_id": str(p_sid),
                "category": "pyq",
                "title": f"Large Personal PYQ {idx}",
                "file": (io.BytesIO(padded_pdf), f"large_{idx}.pdf"),
            },
            content_type="multipart/form-data",
        )
        assert up.status_code == 201, f"Upload {idx} failed: {up.get_json()}"


def test_guest_sample_and_personal_data_isolation_across_analytics_and_plans(client):
    """Sample OS/DBMS/CN data and personal subject data remain strictly isolated across PYQ, readiness, recommendations, and plans."""
    import io
    import pymupdf

    _start_guest(client)
    p_res = client.post(
        "/api/subjects",
        json={"name": "Compiler Design", "subject_code": "CD-401", "description": "Personal course"},
    )
    assert p_res.status_code == 201
    p_sid = p_res.get_json()["subject"]["id"]

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Q1. Explain LALR(1) parser tables and shift-reduce conflicts. [10 Marks]")
    pdf_bytes = doc.tobytes()
    doc.close()
    up = client.post(
        "/api/documents",
        data={
            "subject_id": str(p_sid),
            "category": "pyq",
            "title": "Compiler PYQ 2025",
            "file": (io.BytesIO(pdf_bytes), "cd_pyq.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    doc_id = up.get_json()["document"]["id"]

    pyq_res = client.post("/api/pyq/analyze", json={"subject_id": p_sid, "document_ids": [doc_id]})
    assert pyq_res.status_code == 201
    questions = pyq_res.get_json()["analysis"]["questions"]
    assert len(questions) >= 1
    assert all("LALR" in q["question_text"] or "shift-reduce" in q["question_text"] for q in questions)
    assert not any("Round Robin" in q["question_text"] or "BCNF" in q["question_text"] for q in questions)

    # Readiness & adaptive recommendations scoped to personal subject do not leak sample topics
    ready_p = client.get(f"/api/readiness/overview?subject_id={p_sid}")
    assert ready_p.status_code == 200
    assert "Round Robin" not in str(ready_p.get_json())

    rec_p = client.get(f"/api/adaptive/recommendations?subject_id={p_sid}")
    assert rec_p.status_code == 200
    assert "Round Robin" not in str(rec_p.get_json())

    # Study plans keep sample OS plan separate
    plans = client.get("/api/planner/plans").get_json()["plans"]
    assert len(plans) == 1
    assert "Operating Systems" in plans[0]["title"]
