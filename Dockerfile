FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download models into image
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"
RUN python -c "from sentence_transformers import CrossEncoder; CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

# Copy application code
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

# Copy data (indexes + corpus)
COPY data/ data/

EXPOSE 7860

CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "7860"]
