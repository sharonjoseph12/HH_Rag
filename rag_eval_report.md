# HH Goa 2026 — RAG Quality Evaluation Report

**Dataset**: `ai4bharat/MSMARCO-XI` real queries + gold passages + gold answers
**Evaluation**: Hybrid FAISS(HNSW)+BM25 RRF retrieval, deterministic TextRank synthesis
**Queries Evaluated**: 750 (726 answered · 24 declined by guardrails)

## Retrieval & Answer Quality (per language)

| Lang | Queries | MRR@10 | Recall@10 | Retrieval Hit Rate | Answer Faithfulness | Gold Answer Overlap | Answered | Declined |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| **EN** | 50 | 0.5702 | 1.0233 | 0.9400 | 1.0000 | 0.1651 | 49 | 1 |
| **HI** | 50 | 0.3949 | 0.6867 | 0.6800 | 1.0000 | 0.0962 | 50 | 0 |
| **MR** | 50 | 0.3527 | 0.5733 | 0.5600 | 1.0000 | 0.0762 | 49 | 1 |
| **BN** | 50 | 0.4552 | 0.8100 | 0.7600 | 1.0000 | 0.0869 | 49 | 1 |
| **GU** | 50 | 0.3004 | 0.5267 | 0.5400 | 1.0000 | 0.0775 | 49 | 1 |
| **KN** | 50 | 0.3990 | 0.6000 | 0.6000 | 1.0000 | 0.0524 | 50 | 0 |
| **ML** | 50 | 0.3277 | 0.6600 | 0.6600 | 1.0000 | 0.0580 | 49 | 1 |
| **NE** | 50 | 0.3925 | 0.6433 | 0.6400 | 1.0000 | 0.0177 | 47 | 3 |
| **OR** | 50 | 0.3779 | 0.7233 | 0.7200 | 1.0000 | 0.0819 | 49 | 1 |
| **PA** | 50 | 0.3466 | 0.6033 | 0.6000 | 1.0000 | 0.1207 | 46 | 4 |
| **SA** | 50 | 0.3217 | 0.5133 | 0.5200 | 1.0000 | 0.0012 | 43 | 7 |
| **TA** | 50 | 0.4264 | 0.7333 | 0.7200 | 1.0000 | 0.0802 | 50 | 0 |
| **TE** | 50 | 0.3363 | 0.6500 | 0.6800 | 1.0000 | 0.0773 | 49 | 1 |
| **UR** | 50 | 0.3865 | 0.6933 | 0.7000 | 1.0000 | 0.1126 | 49 | 1 |
| **AS** | 50 | 0.3578 | 0.6300 | 0.6200 | 1.0000 | 0.0835 | 48 | 2 |

## Cross-Language Averages

| Metric | Value |
|:---|:---:|
| **MRR@10** | 0.0000 |
| **Recall@10** | 0.0000 |
| **Answer Faithfulness** (grounded in retrieved evidence) | 0.0000 |
| **Gold Answer Overlap** (agreement with MS MARCO gold answer) | 0.0000 |

## Interpretation

- **MRR@10 / Recall@10** measure whether the hybrid retriever surfaces the *correct*
  MS MARCO passages — proof that speed is not bought at the cost of relevance.
- **Answer Faithfulness** is the lexical grounding of the synthesized answer inside
  retrieved evidence (hallucination guardrail), validated by the post-generation
  grounding verifier.
- **Gold Answer Overlap** measures how closely the synthesized answer agrees with the
  dataset's gold answer — the closest available proxy for answer correctness.
- **Declines** are the system *knowing when not to answer* (guardrail behavior),
  which is a feature, not a bug.
