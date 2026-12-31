"""Download and SHA-256-verify the pinned INT8 ONNX MiniLM model for clean-clone builds."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download

HF_MODEL_REVISION = os.getenv(
    "HF_MODEL_REVISION", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
)
TARGET_DIR = Path(
    os.getenv("TARGET_MODEL_DIR", "/app/instance/models/all-MiniLM-L6-v2")
)
EXPECTED_FILES = {
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "config.json": "953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41",
}


def main() -> None:
    """Fetch pinned model files, verify SHA-256 digests, and remove HF cache."""
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    for fname, expected_sha in EXPECTED_FILES.items():
        downloaded = Path(
            hf_hub_download(
                repo_id="sentence-transformers/all-MiniLM-L6-v2",
                filename=fname,
                revision=HF_MODEL_REVISION,
                local_dir=str(TARGET_DIR),
            )
        )
        actual_sha = hashlib.sha256(downloaded.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            raise RuntimeError(
                f"Checksum mismatch for {fname}: {actual_sha} != {expected_sha}"
            )
    shutil.rmtree(TARGET_DIR / ".cache", ignore_errors=True)
    print(f"Verified INT8 ONNX model artifacts installed in {TARGET_DIR}")


if __name__ == "__main__":
    main()
