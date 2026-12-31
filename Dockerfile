# Single-domain production Dockerfile (React/Vite frontend + Flask/Gunicorn backend)
# Stage 1: Build static React frontend
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./

ARG VITE_API_BASE_URL=""
ARG VITE_GOOGLE_AUTH_ENABLED=false
ARG VITE_GOOGLE_CLIENT_ID=""
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_GOOGLE_AUTH_ENABLED=$VITE_GOOGLE_AUTH_ENABLED \
    VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID

RUN npm run build

# Stage 2: Flask + Gunicorn + INT8 ONNX runtime
FROM python:3.14-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MALLOC_ARENA_MAX=2 \
    TOKENIZERS_PARALLELISM=false \
    ONNX_GRAPH_OPT_LEVEL=basic \
    ONNX_EMBEDDING_BATCH_SIZE=8 \
    ONNX_CACHE_MAX_SIZE=256 \
    FRONTEND_DIST_DIR=/app/frontend_dist

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY backend/fetch_onnx_model.py ./fetch_onnx_model.py
ARG INSTALL_ONNX_MODEL=true
ARG HF_MODEL_REVISION=1110a243fdf4706b3f48f1d95db1a4f5529b4d41
RUN if [ "$INSTALL_ONNX_MODEL" = "true" ]; then HF_MODEL_REVISION="$HF_MODEL_REVISION" python fetch_onnx_model.py; fi

COPY backend/ ./
COPY --from=frontend-builder /frontend/dist /app/frontend_dist

RUN mkdir -p /app/instance/uploads /app/instance/avatars \
    && useradd -m appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '5000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health')" || exit 1

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 4 --timeout 120 --max-requests 500 --max-requests-jitter 50 run:app"]
