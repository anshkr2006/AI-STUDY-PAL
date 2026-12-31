FROM python:3.14-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MALLOC_ARENA_MAX=2 \
    TOKENIZERS_PARALLELISM=false \
    ONNX_GRAPH_OPT_LEVEL=basic \
    ONNX_EMBEDDING_BATCH_SIZE=8 \
    ONNX_CACHE_MAX_SIZE=256

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

ARG INSTALL_ONNX_MODEL=true
ARG HF_MODEL_REVISION=1110a243fdf4706b3f48f1d95db1a4f5529b4d41
RUN if [ "$INSTALL_ONNX_MODEL" = "true" ]; then \
      HF_MODEL_REVISION="$HF_MODEL_REVISION" python - <<'EOF'
import hashlib, os, shutil
from pathlib import Path
from huggingface_hub import hf_hub_download

target = Path('/app/instance/models/all-MiniLM-L6-v2')
rev = os.environ['HF_MODEL_REVISION']
expected = {
    'onnx/model_quint8_avx2.onnx': 'b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21',
    'tokenizer.json': 'be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037',
    'config.json': '953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41',
}
for fname, digest in expected.items():
    p = Path(hf_hub_download(repo_id='sentence-transformers/all-MiniLM-L6-v2', filename=fname, revision=rev, local_dir=str(target)))
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    assert actual == digest, f'Checksum mismatch for {fname}: {actual} != {digest}'
shutil.rmtree(target / '.cache', ignore_errors=True)
print('Verified INT8 ONNX model artifacts installed.')
EOF
    fi

COPY . .

RUN mkdir -p /app/instance/uploads && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health')" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "120", "--max-requests", "500", "--max-requests-jitter", "50", "run:app"]
