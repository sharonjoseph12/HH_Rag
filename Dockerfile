# syntax=docker/dockerfile:1
# VAANI — Voice Indic RAG | HH Goa 2026
# Multi-stage build: heavy compile+model download in the builder, minimal
# non-root runtime.

FROM python:3.11-slim AS builder

WORKDIR /build

# System deps for building wheels (faiss-cpu needs a C++ toolchain)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Pre-download neural models into the image (saves a network round-trip at boot)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')" \
 && python -c "from sentence_transformers import CrossEncoder; CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# Runtime system deps (no compiler needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Non-root security context
RUN groupadd --gid 10001 appuser \
 && useradd --uid 10001 --gid 10001 --create-home appuser

WORKDIR /app

# Install only the pre-built deps (no compilation at runtime)
COPY --from=builder /install /usr/local
COPY --from=builder /root/.cache/huggingface /root/.cache/huggingface

# Application code
COPY config.py .
COPY app/ app/
COPY pipeline/ pipeline/
COPY chunking/ chunking/
COPY retrieval/ retrieval/
COPY generation/ generation/
COPY guardrails/ guardrails/
COPY stt/ stt/
COPY benchmark/ benchmark/
COPY data_pipeline/ data_pipeline/

# Data artifacts (corpora + 15-language indexes) are copied as build context
COPY data/ data/

# Make the model cache writable by the unprivileged user at runtime
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

# Healthcheck against the /readyz probe (indexes loaded -> ready)
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/readyz', timeout=4)" || exit 1

# HF Spaces + local: bind to $PORT when set (Spaces default 7860)
CMD ["sh", "-c", "uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-7860}"]