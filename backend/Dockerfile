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

COPY fetch_onnx_model.py .
ARG INSTALL_ONNX_MODEL=true
ARG HF_MODEL_REVISION=1110a243fdf4706b3f48f1d95db1a4f5529b4d41
RUN if [ "$INSTALL_ONNX_MODEL" = "true" ]; then HF_MODEL_REVISION="$HF_MODEL_REVISION" python fetch_onnx_model.py; fi

COPY . .

RUN mkdir -p /app/instance/uploads && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health')" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "120", "--max-requests", "500", "--max-requests-jitter", "50", "run:app"]
