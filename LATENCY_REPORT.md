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
| **Hybrid FAISS+BM25 Retrieval** | **4.69** | **9.49** | 29.78 | 280.96 | **428.00** | 16.98 |
| Query Vector Embedding | 20.46 | 24.96 | 31.29 | 51.65 | 98.24 | 21.21 |
| TextRank Synthesis | 0.85 | 1.02 | 1.30 | 1.80 | 8.91 | 0.91 |
| Semantic Cache Lookup | 0.14 | 0.17 | 0.21 | 0.47 | 7.96 | 0.18 |
| Guardrail Grounding Check | 0.46 | 0.59 | 0.80 | 1.42 | 2.97 | 0.51 |
| **Total Post-STT Latency** | **32.64** | **41.99** | 69.47 | 321.35 | **458.49** | 43.59 |

## Guardrail & Cache Statistics

| Metric | Value |
|:---|:---|
| Total Queries | 495 |
| Answered | 476 |
| Declined | 19 |
| Cache Hits | 13 |
| Cache Misses | 242 |
| Cache Hit Rate | 5.1% |

## Per-Language Latency Breakdown

| Language | P50 (ms) | P70 (ms) | P100 (ms) | Mean (ms) | Queries |
|:---|:---|:---|:---|:---|:---|
| **EN** | 44.10 | 49.58 | 147.18 | 49.13 | 33 |
| **HI** | 46.86 | 56.24 | 361.04 | 67.67 | 33 |
| **MR** | 41.61 | 52.81 | 458.49 | 67.05 | 33 |
| **BN** | 43.84 | 48.98 | 401.02 | 67.95 | 33 |
| **GU** | 45.63 | 55.41 | 428.51 | 66.87 | 33 |
| **KN** | 37.20 | 39.91 | 318.82 | 49.58 | 33 |
| **ML** | 55.94 | 70.33 | 403.33 | 75.68 | 33 |
| **NE** | 29.62 | 34.85 | 70.69 | 31.02 | 33 |
| **OR** | 25.28 | 56.10 | 287.22 | 49.62 | 33 |
| **PA** | 24.26 | 26.41 | 39.38 | 23.92 | 33 |
| **SA** | 18.61 | 19.44 | 23.23 | 18.32 | 33 |
| **TA** | 24.44 | 25.71 | 56.72 | 25.24 | 33 |
| **TE** | 19.56 | 21.35 | 34.12 | 20.72 | 33 |
| **UR** | 18.72 | 20.63 | 160.34 | 23.61 | 33 |
| **AS** | 17.20 | 17.88 | 26.25 | 17.43 | 33 |
