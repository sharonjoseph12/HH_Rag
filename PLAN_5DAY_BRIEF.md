# HH Goa 2026 — 5-Day Execution Plan
**Deadline: Aug 22, 2026 — 11:59 PM IST | Tag: `#RAGInGoa`**

---

## 🔒 Locked System Architecture
- **Languages**: English (`en`), Hindi (`hi`), Marathi (`mr`) (Single source of truth: `config.LANGUAGES`).
- **STT**: Sarvam Saaras v3 API (`saaras:v3` with `saarika:v2.5` fallback) with retry wrapper and text bypass for testing.
- **Latency Budget**: 
  - Vector retrieval stage: **< 50ms** (FAISS HNSW CPU).
  - Total pipeline post-STT: **< 200ms** (Cold uncached queries).
- **Generation Path**: Deterministic Non-LLM TextRank graph centrality + SVD sentence salience. 100% grounded by construction (0% hallucination risk).
- **Harness**: Hand-rolled async pipeline orchestrator, Pydantic v2 stage boundaries, per-stage telemetry (`StageTiming`), structured decline codes.

---

## 📅 Day-by-Day Execution Matrix

### Day 1 (Aug 18) — Corpus & Multi-Strategy Chunking
1. **Setup**:
   - Create repo, venv, `.env` with `SARVAM_API_KEY`, `HF_TOKEN`.
   - Install dependencies: `fastapi`, `uvicorn`, `pydantic`, `faiss-cpu`, `sentence-transformers`, `rank-bm25`, `datasets`, `sarvamai`.
2. **Corpus Extraction (`ai4bharat/MSMARCO-XI`)**:
   - Stream & extract 50,000 passages each for `en`, `hi`, `mr`.
   - Deduplicate, normalize unicode scripts (Devanagari + Latin), save to `data/processed/{lang}_corpus.parquet`.
3. **Chunking Matrix (Addresses "Vast Chunking" criteria)**:
   - **Strategy A (Passage-Native)**: Preserves MS MARCO passage boundaries with query-metadata mapping.
   - **Strategy B (Sentence-Window)**: 1-sentence focus chunk with $\pm 1$ sentence context expansion.
   - **Strategy C (Semantic Boundary)**: Split long passages at cosine distance inflection points between adjacent sentences.

---

### Day 2 (Aug 19) — Embeddings, FAISS HNSW & Hybrid Index (Colab GPU)
1. **Vectorization**:
   - Batch-encode corpora using `intfloat/multilingual-e5-small` with `passage: ` prefix.
   - Compute corpus cluster centroids per language for off-topic guardrail.
2. **FAISS Indexing**:
   - Build `IndexHNSWFlat` ($M=32$, $efSearch=64$) per language for sub-1ms CPU search.
   - Save indexes to `data/indexes/{lang}_hnsw.faiss` + metadata JSON mappings.
3. **Hybrid Sparse-Dense Fusion**:
   - Build Indic-tokenized BM25 index per language.
   - Implement Reciprocal Rank Fusion (RRF $k=60$) combining FAISS + BM25 scores.

---

### Day 3 (Aug 20) — TextRank Synthesis, Guardrails & STT Harness
1. **Deterministic Context Synthesis (`generation/extractive.py`)**:
   - Extract sentence nodes from top-ranked chunks.
   - Compute sentence-sentence cosine similarity matrix and power-iterate for TextRank graph centrality.
   - Return top 1–2 salient sentences in original document order.
2. **Cascaded Guardrails (`guardrails/`)**:
   - **Pre-Retrieval Tier 1**: Fast regex injection, jailbreak, and toxicity blocklist.
   - **Pre-Retrieval Tier 2 (Off-Topic)**: Centroid distance check ($\text{cosine\_dist}(\mathbf{q}, \mathbf{C}) > \theta \implies$ decline).
   - **Pre-Retrieval Tier 3 (Intent)**: Question vs non-factual chitchat detector.
   - **Post-Retrieval Gate**: Minimum relevance score threshold (declines if no relevant passages exist).
   - **Post-Generation Gate**: N-gram token overlap / grounding verification against retrieved source.
3. **STT Integration (`stt/sarvam_client.py`)**:
   - Connect Sarvam Saaras v3 STT (`saaras:v3` model string, fallback `saarika:v2.5`) with exponential backoff (max 2 retries).
   - Audio preprocessing: FFmpeg 16kHz mono normalization.

---

### Day 4 (Aug 21) — Benchmarking, Live API & Deployment
1. **Benchmark Suite (`benchmark/run_latency_bench.py`)**:
   - Evaluate across 300+ test queries per language (in-domain, out-of-domain, adversarial).
   - Export explicit **P50, P70, P90, P99, P100** latency tables for:
     - Embedding Vectorization
     - FAISS HNSW Graph Search
     - Hybrid RRF Fusion
     - TextRank Synthesis
     - Guardrails Overhead
     - End-to-End Post-STT Latency (< 50ms retrieval / < 200ms end-to-end)
2. **Web UI & API (`app/`)**:
   - FastAPI server with public `/query`, `/health`, and `/benchmark` endpoints.
   - Dark-mode Command Center UI: Live microphone voice recorder, audio waveform, latency waterfall flamegraph, and guardrail decision badges.
3. **Live Deployment**:
   - Deploy Dockerized container to Hugging Face Spaces / Railway.
   - Verify live URL stability and public endpoint responses.

---

### Day 5 (Aug 22) — Demos, Social Media & Final Submission
1. **Video Production**:
   - **Video 1 (90 seconds)**: Team process video — problem statement, architecture diagram, offline indexing workflow, and guardrail engineering.
   - **Video 2**: Product demo video — live voice input in English, Hindi, and Marathi, sub-50ms retrieval demonstration, and off-topic guardrail rejection demo.
2. **Social Promotion (Mandatory)**:
   - Every team member posts both videos on **Instagram**, **X (Twitter)**, and **LinkedIn**.
   - Must include `#RAGInGoa` and project links.
   - Ensure at least one Instagram account is public.
3. **Submission**:
   - Final audit of GitHub repository: clean code, instructions, benchmark markdown, latency charts.
   - Submit Google Form before **11:59 PM IST** (No resubmissions permitted).

---

## 🏆 Standout Differentiators vs Standard Submissions
1. **Honest Latency Transparency**: Real P50/P70/P100 percentiles with full stage breakdown instead of single-query best-case cherry-picking.
2. **Zero-Hallucination Extractive Core**: TextRank centrality guarantees zero fabrication in sub-10ms.
3. **Multi-Strategy Chunking Compliance**: Distinct evaluation and ablation comparing native passages vs sentence-window vs semantic splits.
4. **Structured Decline Auditing**: Explicit telemetry codes (`OFF_TOPIC`, `NO_RELEVANT_CONTEXT`, `UNSAFE_PROMPT`) proving system knows when *not* to answer.

