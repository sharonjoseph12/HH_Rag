# HH Goa 2026 — Submission Latency Benchmark Report
**Date**: August 2026  
**Target SLAs**: Retrieval `< 50ms` | Cold Post-STT Pipeline `< 200ms` | Hallucination `0%`  
**Dataset**: `ai4bharat/MSMARCO-XI` (150,000 Passages: EN, HI, MR)  
**Total Queries Evaluated**: 300 queries  

| Pipeline Stage / Metric | P50 (ms) | P70 (ms) | P90 (ms) | P99 (ms) | P100 (ms) | Mean (ms) |
|:---|:---|:---|:---|:---|:---|:---|
| **Hybrid FAISS+BM25 Retrieval** | **161.72** | **208.88** | **278.14** | **367.93** | **400.75** | 154.55 |
| Query Vector Embedding | 14.18 | 15.52 | 20.01 | 23.50 | 25.25 | 15.15 |
| TextRank Synthesis | 57.77 | 66.91 | 98.04 | 180.49 | 220.39 | 62.66 |
| Guardrail Grounding Check | 0.19 | 0.22 | 0.27 | 0.40 | 0.51 | 0.20 |
| **Total Post-STT Latency** | **233.93** | **296.81** | **361.63** | **484.54** | **591.44** | 225.25 |
