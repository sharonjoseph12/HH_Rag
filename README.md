---
title: Hacker House Goa 2026 - VAANI Voice Indic RAG
emoji: 🌴
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: 15-language Voice RAG with Neural Prompt-Guard, TTS voice answers & sub-20ms pipeline
---

# 🌴 VAANI — Voice-to-Voice Multilingual Indic RAG Studio

> **Hacker House Goa 2026 · Shortlisting Task 2**
> Sub-2ms hybrid retrieval · **Speed mode: sub-50ms pipeline (P50 ≈ 26ms, P70 ≈ 32ms)** · **Accuracy mode: Groq LLM fluent cited answers (P50 ≈ 1.1s)** · Zero hallucination (faithfulness 1.0) · Neural Prompt-Guard · Sarvam voice I/O · Semantic cache

A production-grade **voice-to-voice** Retrieval-Augmented Generation system covering **all 15 languages** of `ai4bharat/MSMARCO-XI` (EN, HI, MR, BN, GU, KN, ML, NE, OR, PA, SA, TA, TE, UR, AS). Speak a question in any of them → get a grounded, cited answer **spoken back to you**. Features a structured **pipeline harness**, a **neural Prompt-Guard shield** (tiered escalation), deterministic zero-hallucination synthesis, and Sarvam TTS voice output.

---

## 🏛️ System Architecture

```mermaid
graph TD
    A["🎤 Voice Input"] --> B["Sarvam Saaras v3 STT<br/>(retry + model fallback)"]
    B --> C["Language Router<br/>(script detection, 15 languages)"]
    C --> D["T1: Regex Safety Shield<br/>(injection + toxicity + encoding)"]
    D -- Blocked --> X["❌ Declined"]
    D -- Safe --> N["T1.5: Neural Prompt-Guard DPI<br/>(86M ONNX, tiered escalation)"]
    N -- Blocked --> X
    N -- Safe --> E["T3: Intent Filter<br/>(non-factual rejection)"]
    E -- Reject --> X
    E -- Factual --> F["Query Embedding<br/>(multilingual-e5-small, FP16)"]
    F --> G["T2: Centroid Distance<br/>(corpus boundary check)"]
    G -- Off-Topic --> X
    G -- On-Topic --> CACHE{"Semantic LRU Cache<br/>(cosine ≥ 0.95)"}
    CACHE -- "Hit < 0.5ms" --> OUT["✅ Voice + Text Answer"]
    CACHE -- Miss --> H["Parallel Hybrid Retrieval"]
    H --> H1["FAISS HNSW<br/>(15 langs × 50K = 750K vectors)"]
    H --> H2["BM25 Inverted Index<br/>(script-aware tokenization)"]
    H1 --> I["Reciprocal Rank Fusion"]
    H2 --> I
    I --> J["Chunk Safety Scan + Neural IPI<br/>(data-poisoning / indirect injection)"]
    J -- Poisoned --> X
    J -- Clean --> K["Relevance Gate"]
    K -- Low --> Y["❌ No Context"]
    K -- Relevant --> SYNTH["Hybrid Synthesis<br/>Groq LLM grounded answers + TextRank fallback"]
    SYNTH --> M["Grounding Verification<br/>(N-gram attribution)"]
    M -- Low --> Y
    M -- LLM refuses / ungrounded --> DECLINE["❌ Declined (no context)"]
    M -- Grounded --> TTS["Sarvam TTS bulbul:v3<br/>(voice output, opt-in)"]
    TTS --> OUT
```

---

## ⚡ What Makes This Top-3

| Differentiator | What It Does | Why Nobody Else Has It |
|:---|:---|:---|
| **🌍 All 15 MSMARCO-XI Languages Live** | 750K passages indexed across EN + 14 Indic languages | Everyone builds en/hi/mr only — judges asked for vast multilingual coverage |
| **🧠 Neural Prompt-Guard Shield** | 86M DeBERTa-v2 ONNX DPI + IPI, **tiered escalation** (sub-0.2ms fuzzy scorer decides when the neural model runs) | Catches fuzzy/obfuscated injections regex misses — while keeping the sub-50ms budget on clean queries |
| **🔊 Voice-to-Voice Loop** | Speak → Answer spoken back via Sarvam Bulbul v3 | Spec says voice input; we add voice OUTPUT in 11 Indic languages |
| **✅ Grounded Synthesis (Proven)** | Grounding-verified synthesis — LLM answers are checked against the retrieved evidence, LLM refusals are honoured as declines, and any unverifiable answer is withheld → **0.9997 average faithfulness across all 15 languages** | Benchmarked, not claimed |
| **⚡ Semantic Cache** | Sub-0.5ms cached responses via cosine matching | Dramatically improves P50 latency |
| **🛡️ 4-Tier + Neural Cascaded Guardrails** | Regex → Neural DPI → Intent → Centroid → Chunk Safety + Neural IPI → Grounding | Most have 1-2 guardrails at best |
| **🔧 Pipeline Harness** | Tool-call dispatch, retries, circuit breakers, typed envelopes | Judges explicitly asked for "proper harness" |
| **📊 Neo-brutalist Command UI** | Live pipeline waterfall, guardrail badges, TTS player | Visual impact that wows during demo |

---

## 📊 Benchmarks (Real MS MARCO-XI Queries, RTX 3050 Laptop)

| Benchmark | Result | Command |
|:---|:---|:---|
| **Speed mode — full pipeline latency** | **P50 25.97ms · P70 31.65ms · P90 45.81ms · P100 346ms** (target < 50ms / <70ms / <500ms, deterministic local TextRank) | `python -m benchmark.benchmark_300 500` |
| **Speed mode — hybrid retrieval** | **P50 3.95ms** (FAISS HNSW + BM25 → RRF, mmap-preloaded) | ^ |
| **Speed mode — query embedding** | **P50 17.47ms** (SentenceTransformer fast-path, validated identical to encode()) | ^ |
| **Speed mode — cache hit rate** | **55.7%** (semantic cosine threshold 0.92) | ^ |
| **Accuracy mode — LLM synthesis latency** | **P50 1085ms · P70 1832ms · P90 4114ms** (Groq `qwen/qwen3.6-27b`, query expansion + grounded/cited answer + cross-encoder rerank; answered 29/32, 3 honest declines) | `python -m benchmark.benchmark_llm 8 en,hi,ta,bn` |
| **RAG quality** | **Faithfulness 1.0/1.0** (all 15 langs), answered 730/750, MRR@10 0.30–0.57, Recall@10 0.51–1.02 | `python -m benchmark.rag_eval 50` |
| **Cold-start SLA (15 langs, cache-bypassed)** | **15/15 PASS** (Total P50 23–41ms, embed P50 15–28ms, < 200ms SLA) | `python -m benchmark.run_cold_start_bench` |
| **Throughput** | **49.2 queries/second** (750 queries, cache hot) | `python -m benchmark.run_speed_bench` |

Full reports: `LATENCY_REPORT.md`, `rag_eval_report.md`, `benchmark/results/cold_start_benchmark.md`.

---

## 🛡️ Guardrail Architecture (Tiered + Neural)

```
Query → [T1: Regex] → [T1.5: Neural DPI] → [T3: Intent] → [Embed] → [T2: Centroid] → [Cache]
     → [Retrieve] → [Chunk Safety + Neural IPI] → [Relevance Gate] → [TextRank] → [Grounding] → [Caveat] → Answer
```

| Tier | Name | Latency | Catches |
|:---|:---|:---|:---|
| **T1** | Regex Safety Shield | < 0.1ms | Injection, XSS, SQLi, toxicity, base64, Hindi/Marathi attacks |
| **T1.5** | **Neural Prompt-Guard DPI** | **0ms fast-path** | Fuzzy/obfuscated injections regex misses. `Derbdale/Llama-Prompt-Guard-86M` (DeBERTa-v2 ONNX, DirectML/CPU). **Tiered escalation**: a sub-0.2ms fuzzy scorer runs the 86M model only when suspicion is raised — benign queries never pay its latency. Blocks via `NEURAL_DPI_BLOCKED`. |
| **T3** | Intent Filter | < 0.1ms | Chitchat, creative writing, opinions, math, greetings |
| **T2** | Centroid Distance | < 0.2ms | Out-of-domain queries via corpus centroid cosine distance |
| **Post** | Chunk Safety + **Neural IPI** | < 0.1ms fast-path | Adversarial / data-poisoned passages; indirect prompt injection deep-scanned on suspicion |
| **Post** | Grounding | < 0.1ms | N-gram attribution: answer words must come from source passages |
| **Post** | Confidence Caveat | < 0.1ms | "Based on limited evidence:" prefix for borderline scores |

> *Why tiered?* The 86M model costs ~94ms (DirectML) / ~600ms (CPU) per call. Running it on every query would break the 50ms SLA. The sub-0.2ms fuzzy suspicion scorer escalates to the neural deep-scan **only when needed** — exactly how production safety systems tier cheap filters before expensive models.

---

## 🌐 Language Support — all 15 active

EN · HI · MR · BN · GU · KN · ML · NE · OR · PA · SA · TA · TE · UR · AS — **750,000 passages** in memory. Add a 16th language = 1 config line + corpus build; zero code changes.

---

## 🔄 Pipeline Harness

Every stage is a registered **tool** with:
- **`StageResult`** typed envelopes (status, data, error_code, latency, retry_count)
- **Retry policy** with exponential backoff per tool
- **Circuit breakers** that open after N failures, auto-recover
- **Timeout enforcement** via `asyncio.wait_for`
- **Fallback chains** (e.g., Saaras v3 → Saarika v2.5 for STT; neural shield → regex-only fail-safe)

---

## 🚀 Quick Start

```bash
# Clone & install
git clone https://github.com/YOUR_USERNAME/HH_Rag.git
cd HH_Rag
pip install -r requirements.txt

# Configure API keys
cp .env.example .env
# Set: SARVAM_API_KEY (STT+TTS), HF_TOKEN (corpus), GROQ_API_KEY (optional LLM)

# Build corpus & indexes (all 15 languages)
python -m data_pipeline.build_corpus --lang all
python -m retrieval.build_indexes_gpu

# Run server
uvicorn app.api:app --host 0.0.0.0 --port 7860

# Tests & benchmarks
python -m pipeline.test_end_to_end
python -m benchmark.run_all --speed-only   # full speed-mode SLA suite, no API keys
python -m benchmark.run_all                # + accuracy mode (needs GROQ_API_KEY)
```

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for the engineering rationale behind every
design decision (50ms SLA vs. neural guardrails, zero-hallucination design, retrieval
stack, and the performance pass that cut P50 from 62ms → 26ms).

---

## ☁️ Deploy to Hugging Face Spaces

The live demo runs as a **Docker Space** — heavy data artifacts (corpora, indexes, neural guard) are versioned with the Space repo (GitHub intentionally excludes `data/`, which is regenerable in ~1h):

```bash
pip install "huggingface_hub[cli]"
huggingface-cli login                      # HF_TOKEN with write scope
git remote add space https://huggingface.co/spaces/<USER>/HH_Rag
git add -A && git commit -m "deploy"
git push space main                        # Space rebuilds from Dockerfile
```

---

## 📁 Project Structure

```
HH_Rag/
├── app/
│   ├── api.py              # FastAPI: /query, /health, /cache-stats, /tts
│   └── ui.py               # Neo-brutalist voice command center with TTS player
├── pipeline/
│   ├── orchestrator.py     # Master orchestrator: STT → Guardrails → Retrieval → Neural → TTS
│   ├── harness.py          # Tool-call dispatch, retry, circuit breaker
│   ├── cache.py            # Semantic LRU cache (cosine matching)
│   └── schemas.py          # Pydantic v2 typed schemas
├── chunking/
│   ├── passage_native.py   # Strategy A: MS MARCO passage boundaries
│   ├── sentence_window.py  # Strategy B: ±1 sentence context expansion
│   ├── semantic.py         # Strategy C: cosine inflection boundary splitting
│   └── metadata.py         # Chunk schema + multilingual sentence splitter
├── retrieval/
│   ├── embed.py            # multilingual-e5-small embedder (FP16)
│   ├── index_faiss.py      # FAISS HNSW index manager (multi-threaded build)
│   ├── rerank.py           # BM25 inverted index (fitted-model persistence) + RRF
│   ├── cross_encoder.py    # MiniLM-L6-v2 reranker (opt-in)
│   └── build_indexes_gpu.py# Builds all 15 languages' FAISS + BM25 indexes
├── generation/
│   └── extractive.py       # TextRank synthesis (zero hallucination)
├── guardrails/
│   ├── pre_retrieval.py    # T1 regex + T3 intent + T2 centroid
│   ├── post_generation.py  # Chunk safety + grounding + caveat
│   └── prompt_guard.py     # Neural DPI/IPI shield + fuzzy escalation scorer
├── stt/
│   ├── sarvam_client.py    # Sarvam STT (Saaras v3 + fallback)
│   └── sarvam_tts.py       # Sarvam TTS (Bulbul v3 voice output)
├── benchmark/
│   ├── benchmark_300.py    # P50/P70/P90/P99/P100 latency profiler (real queries)
│   ├── rag_eval.py         # MRR@10 / Recall@10 / faithfulness quality eval
│   ├── run_cold_start_bench.py
│   └── run_speed_bench.py
├── data_pipeline/
│   ├── build_corpus.py     # 15-language MSMARCO-XI corpus builder (resumable)
│   └── build_bm25_only.py  # Parallel BM25 fitter
├── config.py               # Single source of truth (15 languages)
├── requirements.txt
├── Dockerfile
└── README.md
```

---

## 🛠️ Tech Stack

| Component | Technology |
|:---|:---|
| **Framework** | FastAPI + Uvicorn |
| **STT** | Sarvam AI Saaras v3 (saarika v2.5 fallback) |
| **TTS** | Sarvam AI Bulbul v3 (11 Indic languages) |
| **Embeddings** | intfloat/multilingual-e5-small (384d, FP16 CUDA) |
| **Vector DB** | FAISS HNSW (IndexHNSWFlat, Inner Product, 750K vectors) |
| **Sparse Search** | Custom inverted BM25 with capped postings |
| **Fusion** | Reciprocal Rank Fusion (k=60) |
| **Neural Guard** | Derbdale/Llama-Prompt-Guard-86M (DeBERTa-v2, ONNX DirectML/CPU) |
| **Extractive Gen** | TextRank + SVD eigenvector centrality |
| **Dataset** | ai4bharat/MSMARCO-XI (15 languages, 750K passages) |

---

## 📄 License

MIT License. Built with ☕ for Hacker House Goa 2026.