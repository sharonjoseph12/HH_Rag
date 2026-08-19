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
| **Hybrid FAISS+BM25 Retrieval** | **3.95** | **7.67** | 22.18 | 215.80 | **315.40** | 13.66 |
| Query Vector Embedding | 17.47 | 20.16 | 26.31 | 47.75 | 68.37 | 19.23 |
| TextRank Synthesis | 0.86 | 0.99 | 1.24 | 1.79 | 7.07 | 0.95 |
| Semantic Cache Lookup | 0.10 | 0.11 | 0.13 | 0.36 | 1.05 | 0.11 |
| Guardrail Grounding Check | 0.45 | 0.52 | 0.74 | 1.29 | 2.05 | 0.50 |
| **Total Post-STT Latency** | **25.97** | **31.65** | 45.81 | 223.75 | **345.98** | 33.31 |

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
| **EN** | 39.53 | 45.64 | 78.73 | 42.25 | 33 |
| **HI** | 30.68 | 35.58 | 222.14 | 42.09 | 33 |
| **MR** | 28.59 | 33.57 | 205.62 | 36.96 | 33 |
| **BN** | 27.20 | 35.18 | 248.90 | 42.37 | 33 |
| **GU** | 31.32 | 36.81 | 176.75 | 38.00 | 33 |
| **KN** | 24.16 | 26.34 | 267.80 | 33.78 | 33 |
| **ML** | 26.94 | 32.14 | 258.69 | 33.48 | 33 |
| **NE** | 22.21 | 26.59 | 36.41 | 22.32 | 33 |
| **OR** | 27.11 | 36.14 | 345.98 | 42.51 | 33 |
| **PA** | 23.14 | 35.22 | 336.78 | 40.23 | 33 |
| **SA** | 21.49 | 23.68 | 29.44 | 20.86 | 33 |
| **TA** | 25.04 | 30.31 | 48.31 | 27.06 | 33 |
| **TE** | 27.57 | 32.81 | 45.39 | 29.31 | 33 |
| **UR** | 20.74 | 25.16 | 213.28 | 27.54 | 33 |
| **AS** | 20.29 | 23.20 | 34.87 | 20.88 | 33 |
