"""Reproducible offline evaluation benchmark for AI Study Pal V2 Phase 3."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.pyq_analyzer import (
    analyze_pyq_questions,
    extract_questions_from_document,
)
from app.services.quiz_generator import generate_grounded_mcqs, validate_mcq_payload
from app.services.syllabus_analyzer import analyze_topics_against_notes
from app.services.viva_engine import evaluate_viva_answer
from app.services.weakness_engine import compute_topic_mastery_and_weaknesses


def _prf1(y_true: list[str], y_pred: list[str], labels: list[str]) -> dict[str, float]:
    correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
    acc = correct / len(y_true) if y_true else 0.0
    precs, recs, f1s = [], [], []
    for lbl in labels:
        tp = sum(1 for a, b in zip(y_true, y_pred) if a == lbl and b == lbl)
        fp = sum(1 for a, b in zip(y_true, y_pred) if a != lbl and b == lbl)
        fn = sum(1 for a, b in zip(y_true, y_pred) if a == lbl and b != lbl)
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) else 0.0
        precs.append(p)
        recs.append(r)
        f1s.append(f1)
    n = len(labels) or 1
    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(sum(precs) / n, 4),
        "macro_recall": round(sum(recs) / n, 4),
        "macro_f1": round(sum(f1s) / n, 4),
    }


def evaluate_dataset(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    mistakes: list[str] = []

    # 1. Syllabus Gap Analysis
    syl_true, syl_pred = [], []
    for case in data["syllabus_cases"]:
        res = analyze_topics_against_notes(
            [{"unit_name": case["subject"], "unit_order": 1, "topics": [case["topic"]]}],
            [
                {
                    "document_id": 1,
                    "document_title": case["note_title"],
                    "category": "notes",
                    "page_number": 1,
                    "text_content": case["note_text"],
                }
            ],
        )
        pred = res["topics"][0]["status"] if res["topics"] else "missing"
        syl_true.append(case["expected_status"])
        syl_pred.append(pred)
        if pred != case["expected_status"]:
            mistakes.append(f"syllabus:{case['id']} expected={case['expected_status']} got={pred}")
    syl_metrics = _prf1(syl_true, syl_pred, ["covered", "partial", "missing"])

    # 2. PYQ Intelligence
    pyq_q_ok = 0
    pyq_rep_tp = pyq_rep_fp = pyq_rep_fn = 0
    for case in data["pyq_cases"]:
        all_qs = []
        for p in case["papers"]:
            qs = extract_questions_from_document(
                p["document_id"],
                p["title"],
                [{"page_number": 1, "text_content": p["text"]}],
            )
            all_qs.extend(qs)
        if len(all_qs) == case["expected_question_count"]:
            pyq_q_ok += 1
        else:
            mistakes.append(
                f"pyq:{case['id']} expected_q={case['expected_question_count']} got={len(all_qs)}"
            )
        syl_topics = [{"topic_name": t, "unit_name": case["subject"]} for t in case["topics"]]
        grouped, _ = analyze_pyq_questions(all_qs, syl_topics)
        by_group: dict[int, list[int]] = {}
        for idx, q in enumerate(grouped):
            gid = q.get("repeat_group_id")
            if gid is not None:
                by_group.setdefault(int(gid), []).append(idx)
        pred_idx_pairs: set[tuple[int, int]] = set()
        for idxs in by_group.values():
            idxs_sorted = sorted(idxs)
            for i in range(len(idxs_sorted)):
                for j in range(i + 1, len(idxs_sorted)):
                    pred_idx_pairs.add((idxs_sorted[i], idxs_sorted[j]))
        exp_pairs = {tuple(sorted(pair)) for pair in case["expected_repeated_pairs"]}
        pyq_rep_tp += len(pred_idx_pairs & exp_pairs)
        pyq_rep_fp += len(pred_idx_pairs - exp_pairs)
        pyq_rep_fn += len(exp_pairs - pred_idx_pairs)
        if pred_idx_pairs != exp_pairs:
            mistakes.append(f"pyq:{case['id']} repeat_pairs expected={sorted(exp_pairs)} got={sorted(pred_idx_pairs)}")

    p_rep = pyq_rep_tp / (pyq_rep_tp + pyq_rep_fp) if (pyq_rep_tp + pyq_rep_fp) else 0.0
    r_rep = pyq_rep_tp / (pyq_rep_tp + pyq_rep_fn) if (pyq_rep_tp + pyq_rep_fn) else 0.0
    f1_rep = (2 * p_rep * r_rep / (p_rep + r_rep)) if (p_rep + r_rep) else 0.0
    pyq_metrics = {
        "extraction_exact_rate": round(pyq_q_ok / max(1, len(data["pyq_cases"])), 4),
        "repeat_precision": round(p_rep, 4),
        "repeat_recall": round(r_rep, 4),
        "repeat_f1": round(f1_rep, 4),
    }

    # 3. Quiz Generation
    quiz_ok = 0
    valid_mcq_count = 0
    total_mcqs = 0
    expected_non_empty_cases = 0
    non_empty_failures = 0
    comparison_mcqs = 0
    question_types: set[str] = set()
    for case in data["quiz_cases"]:
        mcqs = generate_grounded_mcqs(
            case["topic"],
            "medium",
            3,
            [
                {
                    "document_id": 1,
                    "document_title": case["subject"],
                    "page_number": 1,
                    "text_content": case["text"],
                }
            ],
        )
        total_mcqs += len(mcqs)
        if case["expect_non_empty"]:
            expected_non_empty_cases += 1
            if not mcqs:
                non_empty_failures += 1
        for m in mcqs:
            if not validate_mcq_payload(m):
                valid_mcq_count += 1
            q_type = str(m.get("question_type") or "")
            if q_type:
                question_types.add(q_type)
                if q_type == "comparison":
                    comparison_mcqs += 1
        has_mcqs = len(mcqs) > 0
        if has_mcqs == case["expect_non_empty"]:
            quiz_ok += 1
        else:
            mistakes.append(f"quiz:{case['id']} expected_non_empty={case['expect_non_empty']} got={len(mcqs)}")
    quiz_metrics = {
        "sample_count": len(data["quiz_cases"]),
        "case_accuracy": round(quiz_ok / max(1, len(data["quiz_cases"])), 4),
        "valid_mcq_rate": round(
            0.0 if (expected_non_empty_cases > 0 and total_mcqs == 0)
            else (valid_mcq_count / max(1, total_mcqs) if total_mcqs else 0.0),
            4,
        ),
        "non_empty_failures": non_empty_failures,
        "comparison_mcqs": comparison_mcqs,
        "total_mcqs_generated": total_mcqs,
        "question_types": sorted(question_types),
    }

    # 4. Viva Evaluation
    viva_ok = 0
    for case in data["viva_cases"]:
        ev = evaluate_viva_answer(case["student_answer"], case["reference"], case["topic"])
        score = float(ev["score"])
        if case["min_score"] <= score <= case["max_score"]:
            viva_ok += 1
        else:
            mistakes.append(
                f"viva:{case['id']}({case['category']}) expected=[{case['min_score']},{case['max_score']}] got={score}"
            )
    viva_metrics = {
        "band_accuracy": round(viva_ok / max(1, len(data["viva_cases"])), 4),
        "passed": viva_ok,
        "total": len(data["viva_cases"]),
    }

    # 5. Weakness Detection
    weak_true, weak_pred = [], []
    for case in data["weakness_cases"]:
        res = compute_topic_mastery_and_weaknesses(
            case["known_topics"], case["attempts"], case["prerequisites"]
        )
        by_topic = {p["topic_name"]: p["status"] for p in res["topics"]}
        for t, exp in case["expected_statuses"].items():
            got = by_topic.get(t, "missing")
            weak_true.append(exp)
            weak_pred.append(got)
            if got != exp:
                mistakes.append(f"weakness:{case['id']}:{t} expected={exp} got={got}")
    weak_metrics = _prf1(weak_true, weak_pred, ["untested", "weak", "developing", "strong"])

    return {
        "split": data["split"],
        "syllabus": syl_metrics,
        "pyq": pyq_metrics,
        "quiz": quiz_metrics,
        "viva": viva_metrics,
        "weakness": weak_metrics,
        "mistakes": mistakes,
    }


def main() -> None:
    ds_dir = Path(__file__).resolve().parent / "datasets"
    results = {
        "dev": evaluate_dataset(ds_dir / "dev_benchmark.json"),
        "held_out": evaluate_dataset(ds_dir / "held_out_benchmark.json"),
        "unseen_reliability": evaluate_dataset(ds_dir / "unseen_reliability_benchmark.json"),
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
