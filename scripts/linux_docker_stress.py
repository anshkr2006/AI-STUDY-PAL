"""
Phase 8O.3 — Linux Docker 512 MiB Memory & Stress Verification Harness.
Runs on the Ubuntu host against a running Docker container constrained to
--memory=512m --memory-swap=512m --cpus=1, sampling cgroup memory & OOM events.
"""

from __future__ import annotations

import concurrent.futures
import csv
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import zlib
import struct
from pathlib import Path

import requests


def _make_png_bytes(width: int = 320, height: int = 240) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw_rows = b"".join(b"\x00" + (b"\x1e\x40\xaf" * width) for _ in range(height))
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw_rows, level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _make_synthetic_pdf(target_bytes: int, topic_text: str, pages_count: int = 15, include_images: bool = False) -> bytes:
    import pymupdf as fitz

    doc = fitz.open()
    para = (
        f"{topic_text}\n"
        "Operating Systems Scheduling and Memory Management: "
        "CPU scheduling algorithms include First-Come First-Served (FCFS), "
        "Shortest Job First (SJF), Priority Scheduling, and Round Robin (RR) with time quantum q. "
        "Paging divides logical memory into fixed-size pages and physical memory into frames, "
        "avoiding external fragmentation. Virtual memory uses demand paging and page replacement "
        "algorithms such as FIFO, Optimal, and Least Recently Used (LRU). "
        "Deadlock requires four Coffman conditions: mutual exclusion, hold and wait, "
        "no preemption, and circular wait.\n\n"
    )
    img_bytes = _make_png_bytes() if include_images else None
    for i in range(pages_count):
        page = doc.new_page()
        page.insert_text((50, 50), f"Page {i + 1}\n" + (para * 4), fontsize=10)
        if img_bytes is not None and i % 3 == 0:
            page.insert_image(fitz.Rect(50, 500, 370, 740), stream=img_bytes)
        raw = doc.tobytes()
        if len(raw) >= target_bytes and i >= 2:
            doc.close()
            return raw

    raw = doc.tobytes()
    doc.close()
    if len(raw) < target_bytes:
        pad_needed = target_bytes - len(raw)
        marker = b"%%EOF"
        idx = raw.rfind(marker)
        comment_line = b"% " + (b"0123456789ABCDEF" * 60) + b"\n"
        repeats = max(1, pad_needed // len(comment_line))
        padding = comment_line * repeats
        if idx != -1:
            raw = raw[:idx] + padding + raw[idx:]
        else:
            raw = raw + b"\n" + padding
    return raw


def _docker_metrics(container_name: str) -> dict:
    """Read cgroup v2/v1 memory metrics and docker stats for the container."""
    metrics: dict[str, object] = {}
    insp = subprocess.run(
        ["docker", "inspect", container_name, "--format", "{{.State.OOMKilled}}|{{.RestartCount}}|{{.State.Status}}"],
        capture_output=True,
        text=True,
    )
    if insp.returncode == 0 and insp.stdout.strip():
        oom_k, restarts, status = insp.stdout.strip().split("|", 2)
        metrics["oom_killed"] = oom_k.lower() == "true"
        metrics["restart_count"] = int(restarts)
        metrics["container_status"] = status

    stats = subprocess.run(
        ["docker", "stats", container_name, "--no-stream", "--format", "{{.MemUsage}}|{{.MemPerc}}|{{.CPUPerc}}"],
        capture_output=True,
        text=True,
    )
    if stats.returncode == 0 and stats.stdout.strip():
        parts = stats.stdout.strip().split("|")
        metrics["docker_mem_usage"] = parts[0] if len(parts) > 0 else ""
        metrics["docker_mem_pct"] = parts[1] if len(parts) > 1 else ""
        metrics["docker_cpu_pct"] = parts[2] if len(parts) > 2 else ""

    # Read cgroup v2 memory.current, memory.peak, memory.events, memory.stat (anon vs file)
    cg = subprocess.run(
        [
            "docker", "exec", container_name, "sh", "-c",
            "cat /sys/fs/cgroup/memory.current 2>/dev/null || cat /sys/fs/cgroup/memory/memory.usage_in_bytes 2>/dev/null; echo '---'; "
            "cat /sys/fs/cgroup/memory.peak 2>/dev/null || cat /sys/fs/cgroup/memory/memory.max_usage_in_bytes 2>/dev/null; echo '---'; "
            "cat /sys/fs/cgroup/memory.events 2>/dev/null || true; echo '---'; "
            "grep -E '^(anon|file) ' /sys/fs/cgroup/memory.stat 2>/dev/null || true",
        ],
        capture_output=True,
        text=True,
    )
    if cg.returncode == 0:
        sections = cg.stdout.split("---")
        try:
            metrics["cgroup_current_mb"] = round(int(sections[0].strip()) / (1024 * 1024), 2)
        except Exception:
            pass
        try:
            metrics["cgroup_peak_mb"] = round(int(sections[1].strip()) / (1024 * 1024), 2)
        except Exception:
            pass
        if len(sections) > 2:
            for line in sections[2].splitlines():
                if line.startswith("oom"):
                    k, v = line.split()[:2]
                    metrics[f"cgroup_{k}"] = int(v)
        if len(sections) > 3:
            for line in sections[3].splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[0] in ("anon", "file"):
                    metrics[f"cgroup_{parts[0]}_mb"] = round(int(parts[1]) / (1024 * 1024), 2)
    return metrics


def _wait_for_health(base_url: str, timeout_s: int = 90) -> float:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            r = requests.get(f"{base_url}/api/health", timeout=5)
            if r.status_code == 200:
                return round((time.perf_counter() - t0) * 1000, 2)
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Container failed health check within {timeout_s}s")


def _register_and_login(base_url: str, container_name: str, email: str) -> tuple[requests.Session, str]:
    subprocess.run(
        [
            "docker", "exec", container_name, "python", "-c",
            "from app import create_app\nfrom app.extensions import db\nfrom app.models.user import User\n"
            "app = create_app()\n"
            "with app.app_context():\n"
            f"    u = User.query.filter_by(email='{email}').first() or User(name='Linux Stress Student', email='{email}')\n"
            "    u.email_verified = True\n    u.set_password('LinuxStress!2026')\n"
            "    db.session.add(u)\n    db.session.commit()\n",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    s = requests.Session()
    csrf = s.get(f"{base_url}/api/auth/csrf-token", timeout=15).json()["csrf_token"]
    r_login = s.post(
        f"{base_url}/api/auth/login",
        json={"email": email, "password": "LinuxStress!2026"},
        headers={"X-CSRFToken": csrf},
        timeout=15,
    )
    if r_login.status_code != 200:
        raise RuntimeError(f"Login failed: {r_login.status_code} {r_login.text}")
    csrf = s.get(f"{base_url}/api/auth/csrf-token", timeout=15).json()["csrf_token"]
    return s, csrf


def run_benchmark(base_url: str, container_name: str, mode: str, soak_seconds: int) -> dict:
    startup_ms = _wait_for_health(base_url)
    idle_metrics = _docker_metrics(container_name)

    # Verify embedding runtime inside container
    emb_info_proc = subprocess.run(
        [
            "docker", "exec", container_name, "python", "-c",
            "import json; from app.services.embedding_service import get_embedding_runtime_info; print(json.dumps(get_embedding_runtime_info()))",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    emb_info = json.loads(emb_info_proc.stdout.strip().splitlines()[-1])
    if mode == "onnx" and emb_info.get("backend") != "onnx_cpu":
        raise RuntimeError(f"Expected onnx_cpu backend, got: {emb_info}")

    s, csrf = _register_and_login(base_url, container_name, f"stress_{mode}@example.com")
    r_sub = s.post(
        f"{base_url}/api/subjects",
        json={"name": "Operating Systems", "subject_code": "CS301"},
        headers={"X-CSRFToken": csrf},
        timeout=15,
    )
    if r_sub.status_code not in (200, 201):
        raise RuntimeError(f"Subject creation failed: {r_sub.status_code} {r_sub.text}")
    subject_id = r_sub.json()["subject"]["id"]

    pdf_1mb = _make_synthetic_pdf(1024 * 1024, "CPU Scheduling FCFS SJF Round Robin", pages_count=12, include_images=False)
    pdf_5mb = _make_synthetic_pdf(5 * 1024 * 1024, "Memory Management Paging Demand Paging LRU", pages_count=20, include_images=True)

    note_ids = []
    uploads = []
    for label, payload, fname in (("pdf_1mb", pdf_1mb, "n1.pdf"), ("pdf_5mb_img", pdf_5mb, "n5.pdf")):
        t0 = time.perf_counter()
        ru = s.post(
            f"{base_url}/api/documents",
            data={"subject_id": str(subject_id), "category": "notes", "title": label},
            files={"file": (fname, io.BytesIO(payload), "application/pdf")},
            headers={"X-CSRFToken": csrf},
            timeout=60,
        )
        if ru.status_code not in (200, 201):
            raise RuntimeError(f"Document upload {label} failed: {ru.status_code} {ru.text}")
        doc_id = (ru.json().get("document") or {}).get("id")
        if doc_id:
            note_ids.append(doc_id)
        uploads.append({
            "label": label,
            "status": ru.status_code,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "metrics": _docker_metrics(container_name),
        })

    syl_pdf = _make_synthetic_pdf(
        15 * 1024,
        "Unit 1: CPU Scheduling\nTopics: FCFS, SJF, Round Robin\n"
        "Unit 2: Memory Management\nTopics: Paging, Demand Paging, LRU\n",
        pages_count=2,
    )
    syl_id = s.post(
        f"{base_url}/api/documents",
        data={"subject_id": str(subject_id), "category": "syllabus", "title": "OS Syl"},
        files={"file": ("syl.pdf", io.BytesIO(syl_pdf), "application/pdf")},
        headers={"X-CSRFToken": csrf},
        timeout=30,
    ).json()["document"]["id"]

    # Concurrent first-use barrier (5 threads)
    barrier = threading.Barrier(5)
    cookies = s.cookies.get_dict()

    def first_use_fn(idx: int):
        ls = requests.Session()
        ls.cookies.update(cookies)
        lcsrf = ls.get(f"{base_url}/api/auth/csrf-token", timeout=15).json()["csrf_token"]
        barrier.wait(timeout=30)
        tf = time.perf_counter()
        r = ls.post(
            f"{base_url}/api/syllabus/analyze",
            json={
                "subject_id": subject_id,
                "syllabus_document_id": syl_id,
                "units": [
                    {"unit_number": 1, "title": f"CPU Scheduling {idx}", "topics": ["FCFS", "SJF", "Round Robin"]},
                    {"unit_number": 2, "title": f"Memory Management {idx}", "topics": ["Paging", "Demand Paging", "LRU"]},
                ],
                "note_document_ids": note_ids,
            },
            headers={"X-CSRFToken": lcsrf},
            timeout=120,
        )
        return {"worker": idx, "status": r.status_code, "latency_ms": round((time.perf_counter() - tf) * 1000, 2)}

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        first_use = list(pool.map(first_use_fn, range(5)))

    after_first_use_metrics = _docker_metrics(container_name)

    # Academic workflows
    r_quiz = s.post(
        f"{base_url}/api/quizzes/start",
        json={"subject_id": subject_id, "topic_name": "Round Robin", "difficulty": "medium", "count": 3},
        headers={"X-CSRFToken": csrf},
        timeout=60,
    )
    r_viva = s.post(
        f"{base_url}/api/viva/sessions",
        json={"subject_id": subject_id, "topic_name": "Round Robin", "difficulty": "medium"},
        headers={"X-CSRFToken": csrf},
        timeout=60,
    )
    r_mock = s.post(
        f"{base_url}/api/mock-exams/start",
        json={"subject_id": subject_id, "title": "Linux Mock", "mode": "university_pattern", "total_marks": 20, "duration_minutes": 30},
        headers={"X-CSRFToken": csrf},
        timeout=60,
    )
    r_ready = s.get(f"{base_url}/api/readiness/overview?subject_id={subject_id}", timeout=30)

    # Concurrency sweep: 1, 3, 5, 10 users
    concurrency = []
    for n_users in (1, 3, 5, 10):
        def flow(_i):
            us = requests.Session()
            t0 = time.perf_counter()
            rh = us.get(f"{base_url}/api/health", timeout=30)
            uc = us.get(f"{base_url}/api/auth/csrf-token", timeout=30).json()["csrf_token"]
            rg = us.post(f"{base_url}/api/guest/start", json={}, headers={"X-CSRFToken": uc}, timeout=60)
            rr = us.get(f"{base_url}/api/readiness/overview", timeout=30)
            return {"statuses": [rh.status_code, rg.status_code, rr.status_code], "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}

        t_c = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=n_users) as pool:
            outs = list(pool.map(flow, range(n_users)))
        wall_ms = round((time.perf_counter() - t_c) * 1000, 2)
        lats = [o["latency_ms"] for o in outs]
        ok_users = sum(1 for o in outs if all(code in (200, 201) for code in o["statuses"]))
        concurrency.append({
            "mode": mode,
            "concurrent_users": n_users,
            "ok_users": ok_users,
            "wall_ms": wall_ms,
            "avg_flow_ms": round(sum(lats) / len(lats), 2),
            "max_flow_ms": max(lats),
            **_docker_metrics(container_name),
        })

    # Sustained soak test if soak_seconds > 0
    soak_result = None
    if soak_seconds > 0:
        stop_ev = threading.Event()
        lock = threading.Lock()
        stats = {"total": 0, "failed": 0}
        samples = []

        def soak_fn(wid: int):
            ws = requests.Session()
            ws.cookies.update(cookies)
            wcsrf = ws.get(f"{base_url}/api/auth/csrf-token", timeout=15).json()["csrf_token"]
            i = 0
            while not stop_ev.is_set():
                for call in (
                    lambda: ws.post(
                        f"{base_url}/api/syllabus/analyze",
                        json={
                            "subject_id": subject_id,
                            "syllabus_document_id": syl_id,
                            "units": [{"unit_number": 1, "title": f"CPU {wid}-{i}", "topics": ["FCFS", "SJF", "Round Robin"]}],
                            "note_document_ids": note_ids,
                        },
                        headers={"X-CSRFToken": wcsrf},
                        timeout=60,
                    ),
                    lambda: ws.get(f"{base_url}/api/readiness/overview?subject_id={subject_id}", timeout=30),
                ):
                    if stop_ev.is_set():
                        break
                    try:
                        resp = call()
                        ok = resp.status_code in (200, 201)
                    except Exception:
                        ok = False
                    with lock:
                        stats["total"] += 1
                        if not ok:
                            stats["failed"] += 1
                i += 1
                time.sleep(0.1)

        threads = [threading.Thread(target=soak_fn, args=(w,), daemon=True) for w in range(2)]
        for t in threads:
            t.start()

        t_start = time.perf_counter()
        while (el := time.perf_counter() - t_start) < soak_seconds:
            time.sleep(min(30.0, max(1.0, soak_seconds - el)))
            with lock:
                tot, fail = stats["total"], stats["failed"]
            samples.append({
                "elapsed_sec": round(time.perf_counter() - t_start, 1),
                "total_requests": tot,
                "failed_requests": fail,
                **_docker_metrics(container_name),
            })

        stop_ev.set()
        for t in threads:
            t.join(timeout=10)

        # Worker graceful reload test (HUP PID 1)
        subprocess.run(["docker", "exec", container_name, "kill", "-HUP", "1"], check=False)
        time.sleep(3)
        post_recycle_health = requests.get(f"{base_url}/api/health", timeout=15).status_code

        soak_result = {
            "duration_sec": round(time.perf_counter() - t_start, 1),
            "total_requests": stats["total"],
            "failed_requests": stats["failed"],
            "post_recycle_health": post_recycle_health,
            "samples": samples,
        }

    final_metrics = _docker_metrics(container_name)
    return {
        "mode": mode,
        "startup_ms": startup_ms,
        "embedding_runtime": emb_info,
        "idle_metrics": idle_metrics,
        "uploads": uploads,
        "first_use_barrier_5": first_use,
        "after_first_use_metrics": after_first_use_metrics,
        "workflows": {
            "quiz": r_quiz.status_code,
            "viva": r_viva.status_code,
            "mock_exam": r_mock.status_code,
            "readiness": r_ready.status_code,
        },
        "concurrency": concurrency,
        "soak": soak_result,
        "final_metrics": final_metrics,
    }


def main():
    mode = sys.argv[sys.argv.index("--mode") + 1]
    base_url = sys.argv[sys.argv.index("--url") + 1]
    container_name = sys.argv[sys.argv.index("--container") + 1]
    soak_seconds = int(sys.argv[sys.argv.index("--soak") + 1]) if "--soak" in sys.argv else 0
    out_file = Path(sys.argv[sys.argv.index("--out") + 1])

    res = run_benchmark(base_url, container_name, mode, soak_seconds)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({
        "mode": mode,
        "startup_ms": res["startup_ms"],
        "backend": res["embedding_runtime"].get("backend"),
        "final_peak_mb": res["final_metrics"].get("cgroup_peak_mb"),
        "oom_killed": res["final_metrics"].get("oom_killed"),
        "soak_reqs": (res["soak"] or {}).get("total_requests"),
        "soak_failed": (res["soak"] or {}).get("failed_requests"),
    }))


if __name__ == "__main__":
    main()
