# HH Goa 2026 — Submission Latency Benchmark Report

**Date**: August 2026
**Target SLA**: Full pipeline `< 50ms` (spec requirement) | Cold Post-STT Pipeline `< 200ms` | Hallucination `0%`
**Dataset**: `ai4bharat/MSMARCO-XI` — REAL MS MARCO queries, all 15 languages
**Generation Mode**: EXTRACTIVE (deterministic extractive TextRank synthesis — local, reproducible, sub-50ms SLA)
**Total Queries Evaluated**: 495 queries (real queries, not passage echoes)
**Hardware**: CUDA GPU execution

## Pipeline Latency Percentiles

| Pipeline Stage / Metric | P50 (ms) | P70 (ms) | P90 (ms) | P99 (ms) | P100 (ms) | Mean (ms) |
|:---|:---|:---|:---|:---|:---|:---|
| **Hybrid FAISS+BM25 Retrieval** | **5.82** | **11.68** | 31.07 | 308.51 | **378.46** | 19.24 |
| Query Vector Embedding | 25.21 | 30.34 | 40.54 | 80.01 | 178.10 | 28.80 |
| TextRank Synthesis | 1.14 | 1.32 | 1.86 | 2.96 | 10.72 | 1.28 |
| Semantic Cache Lookup | 0.12 | 0.14 | 0.20 | 0.90 | 6.74 | 0.17 |
| Guardrail Grounding Check | 0.60 | 0.71 | 1.05 | 1.77 | 2.90 | 0.69 |
| **Total Post-STT Latency** | **37.52** | **45.72** | 65.88 | 289.92 | **411.16** | 48.45 |

## Guardrail & Cache Statistics

| Metric | Value |
|:---|:---|
| Total Queries | 495 |
| Answered | 481 |
| Declined | 14 |
| Cache Hits | 142 |
| Cache Misses | 113 |
| Cache Hit Rate | 55.7% |

## Per-Language Latency Breakdown

| Language | P50 (ms) | P70 (ms) | P100 (ms) | Mean (ms) | Queries |
|:---|:---|:---|:---|:---|:---|
| **EN** | 49.02 | 57.83 | 208.93 | 60.87 | 33 |
| **HI** | 47.59 | 58.40 | 383.94 | 67.48 | 33 |
| **MR** | 37.83 | 45.78 | 411.16 | 62.90 | 33 |
| **BN** | 38.92 | 45.64 | 285.71 | 57.21 | 33 |
| **GU** | 38.64 | 41.75 | 404.90 | 56.93 | 33 |
| **KN** | 38.43 | 45.69 | 381.10 | 52.07 | 33 |
| **ML** | 44.06 | 50.71 | 355.86 | 59.96 | 33 |
| **NE** | 41.87 | 46.22 | 64.96 | 38.59 | 33 |
| **OR** | 40.71 | 63.09 | 284.56 | 56.49 | 33 |
| **PA** | 33.30 | 37.98 | 79.68 | 33.83 | 33 |
| **SA** | 39.59 | 47.28 | 116.25 | 42.93 | 33 |
| **TA** | 42.13 | 47.14 | 62.01 | 40.35 | 33 |
| **TE** | 33.37 | 39.74 | 75.26 | 38.00 | 33 |
| **UR** | 26.18 | 29.17 | 256.61 | 33.45 | 33 |
| **AS** | 26.77 | 29.01 | 36.47 | 25.68 | 33 |
