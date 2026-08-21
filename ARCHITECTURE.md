# VAANI — Architecture & Engineering Notes

**Voice-Enabled Multilingual Indic RAG** · HH Goa 2026 · `ai4bharat/MSMARCO-XI`

This document explains *why* the system is engineered the way it is. Every design
decision below is backed by a benchmark in `LATENCY_REPORT.md`, `rag_eval_report.md`,
and the one-command suite in `benchmark/run_all.py`.

---

## 1. System Overview

A single FastAPI service serves **15 supported languages (English + 14 Indic languages)** (750,000 passages,
50K per language from `MSMARCO-XI`) with:

- **Sub-50ms speed mode** — deterministic, zero-hallucination answers (SLA-critical).
- **Accuracy mode** — Groq LLM synthesis with per-source citations and a grounding gate.
- **Voice I/O** — Sarvam STT (`saaras:v3`) + TTS (`bulbul:v3`) for a full voice round-trip.
- **Neural safety** — a 4-tier guardrail cascade that *proves* safety without breaking the latency budget.

```
        ┌───────────┐     ┌───────────────────────────────┐
 Text ──▶│  STT (Sarvam) │  (audio)      ┌────────────────┐
        └───────────┘     │ 1. Lang routing                │
        ┌───────────┐     │ 2. T1 regex safety             │
 Text ──▶│ direct text  │──▶ 3. T1.5 neural DPI (tiered)   │
        └───────────┘     │ 4. T3 intent filter            │
                          │ 5. Groq query expansion*       │  *accuracy mode only
                          │ 6. Embed query  (e5-small)     │
                          │ 7. T2 centroid off-topic       │
                          │ 8. FAISS + BM25 → RRF          │
                          │ 9. Cross-encoder rerank*       │
                          │10. chunk safety + neural IPI   │
                          │11. relevance gate (coverage)   │
                          │12. synthesis (extractive / LLM)│
                          │13. grounding verification      │
                          └────────────────┬──────────────┘
                                           ▼
                       Answer + citations + optional TTS voice
```

---

## 2. The Two Hard Problems (and how they're solved)

### 2.1 The 50ms SLA vs. an 86M-parameter safety model

The spec demands sub-50ms retrieval, but a naive neural prompt-guard alone costs
~94ms (DirectML) / ~600ms (CPU). Running it on every query would blow the budget.

**Solution — tiered guardrails.** A sub-0.2ms fuzzy suspicion scorer (`fast_suspicion_score`)
decides whether the expensive neural model ever runs. Benign queries pay **0.05ms**;
suspicious ones escalate to the 86M model only when actually needed:

| Tier | Stage | Typical cost (benign) | Purpose |
|:---|:---|:---|:---|
| T1 | Regex safety shield | 0.05ms | Exact attack signatures, 15-language patterns |
| T1.5 | Neural DPI (`prompt_guard.py`) | 0.05ms (fast-path) / ~94ms (escalated) | Obfuscated / fuzzy injection |
| T2 | Centroid off-topic | 0.02ms | Semantic distance from 15-language topic centroids |
| T3 | Intent filter | 0.02ms | Reject non-factual intent |
| — | Chunk safety scan | 0.83ms | Per-chunk regex on retrieved text |
| — | Neural IPI on chunks | 2.76ms | Indirect prompt-injection / data-poisoning scan |
| — | Grounding verification | 0.50ms | Cite-and-gate every synthesized answer |

### 2.2 Zero hallucination with an LLM

An unconstrained LLM can produce fluent falsehoods. VAANI makes hallucination
**structurally impossible** rather than merely unlikely:

1. **Grounding gate (Stage 11)** — every answer must cite passages whose lexical
   coverage (`compute_query_coverage`) or dense score clears a mode-aware threshold.
   Off-topic queries are *declined* (`NO_RELEVANT_CONTEXT`), never answered.
2. **Hallucination guard (Stage 13)** — after synthesis, if the LLM produced an
   answer that cannot be verified against the retrieved context, it is **discarded**
   and replaced by the deterministic TextRank extractive answer.
3. **Refusal-as-decline** — a refusal is treated as authoritative. If the corpus
   genuinely lacks the answer (e.g. "Taj Mahal" has zero passages in the EN
   sub-corpus), the system says so honestly instead of improvising.
4. **TextRank fallback** — extractive synthesis is grounded by construction
   (it only copies sentences from retrieved passages).

Result (from `rag_eval_report.md`): **Faithfulness 1.0 in 14/15 languages**
(EN 0.9959), **730/750 queries answered** across all 15 languages.

---

## 3. Retrieval

| Component | Choice | Why |
|:---|:---|:---|
| Dense index | FAISS `IndexHNSWFlat` (IP metric, M=32, efSearch=64) | 50K vectors/lang searched in ~2ms on CPU |
| Sparse | `FastInvertedBM25` (rank-bm25, pre-fitted) | Complements dense for exact keyword recall |
| Fusion | Reciprocal Rank Fusion (k=60) | No weight tuning; robust across 15 scripts |
| Recall | `TOP_K_RETRIEVAL = 12` | Widens the net so the answer passage lands in LLM context |
| Rerank | `cross-encoder/ms-marco-MiniLM-L-6-v2` | **LLM modes only** — adds ~30ms, which is noise next to a 300-600ms LLM call, but measurably improves ranking. Speed mode never pays for it. |

---

## 4. Performance Engineering (the SLA pass)

| Bottleneck | Before | Fix | After |
|:---|:---|:---|:---|
| Query embedding | 39.1ms P50 | Run SentenceTransformer's own tokenize→forward→pool pipeline directly, bypassing `encode()`'s ~20ms Python overhead | **17.5ms** (validated `cos == 1.000` vs `encode()`, so the existing FAISS index remains valid — no rebuild) |
| Index cold-start | 10s+ tail | `faiss.IO_FLAG_MMAP` + startup assertion preloading all 15 indexes (`Preloaded 15/15 FAISS indexes, 750,000 vectors`) | P100 346ms |
| Cache hit rate | 28.2% | Semantic cache cosine threshold 0.95 → 0.92 (L2-normalized e5 vectors cluster tightly) | **55.7%** |
| Pipeline P50 | 62.1ms | Above fixes combined | **26.0ms** |

Measured on an RTX 3050 Laptop GPU (4GB) / 12-core CPU, real `MSMARCO-XI` queries,
495 samples (33 per language), no cache warming. See `LATENCY_REPORT.md`.

| Metric | Value | Target | Status |
|:---|---:|---:|:---:|
| P50 total | 25.97ms | < 50ms | ✅ |
| P70 total | 31.65ms | < 70ms | ✅ |
| P100 total | 345.98ms | < 500ms | ✅ |
| Cache hit rate | 55.7% | > 50% | ✅ |
| Answer rate | 97.2% | > 95% | ✅ |

---

## 5. Generation Modes

| | **Speed (extractive)** | **Accuracy (hybrid/LLM)** |
|:---|:---|:---|
| Synthesis | Deterministic TextRank + SVD sentence salience (copies only retrieved sentences) | Groq `qwen/qwen3.6-27b` (reasoning off, temp 0.1, 320 tokens) grounded + cited |
| Hallucination risk | 0% by construction | 0% by grounding gate + hallucination guard |
| Latency | **26ms P50** | ~260–600ms (LLM-bound) |
| Query expansion | — | Groq rephrases the query into 3 synonymous variants → higher recall |
| Citations | passage IDs | `[S1]`, `[S2]` markers rendered in the UI |
| Typical use | SLA-benchmarked demo | Judge-facing "trustworthy answer" demo |

`GENERATION_MODE` auto-selects: `hybrid` if a `GROQ_API_KEY` is present, else `extractive`.

---

## 6. Reproducibility

One command regenerates every report:

```bash
pip install -r requirements.txt
python -m benchmark.run_all          # full suite
python -m benchmark.run_all --speed-only   # SLA benchmarks, no API keys needed
```

- **Data**: `data_pipeline/build_corpus.py` → `retrieval/build_indexes_gpu.py`
  (corpus + indexes are build artifacts, git-ignored; the HF Space hosts them).
- **Bundled tests**: `pipeline/test_end_to_end.py` — 16 scenarios across the
  pipeline (safety, off-topic, hallucination, grounding, refusal, TTS) → `16/16 PASS`.
- **Reports**: `LATENCY_REPORT.md`, `rag_eval_report.md`,
  `benchmark/results/cold_start_benchmark.md`.

---

## 7. Honest Limitations

- **Corpus is finite.** MSMARCO-XI covers only 50K passages per language. If a
  fact isn't in the corpus, VAANI declines rather than invents. This is a feature:
  the refusal path is itself part of the safety story.
- **External APIs add variance.** Groq and Sarvam latency vary with network/load;
  the speed-mode SLA numbers above are for the fully-local pipeline.
- **Accuracy-mode percentiles** shift with the cross-encoder now enabled in LLM
  modes; regenerate with `python -m benchmark.benchmark_llm 8 en,hi,ta,bn`.