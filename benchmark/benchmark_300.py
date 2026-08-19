"""
HH Goa 2026 — Comprehensive Benchmark & Percentile Profiler.
Measures P50/P70/P100 per spec requirement across all pipeline stages.
Includes cache-hit vs cache-miss split, per-language breakdown, and guardrail trigger rates.

Runs in SPEED MODE (deterministic extractive TextRank synthesis) by default so the
sub-50ms SLA is proven on a fully local, reproducible pipeline. Accuracy mode
(Groq LLM hybrid synthesis) is measured separately by `benchmark_llm.py`.
"""

import asyncio
import json
import sys
import time
from pathlib import Path
import numpy as np

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.orchestrator import get_orchestrator
from pipeline.schemas import QueryRequest


def torch_available_cuda() -> bool:
    try:
        import torch
        return bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001
        return False


def sample_queries_from_corpus(lang_code: str, count: int = 100) -> list[str]:
    """Sample REAL MS MARCO queries (extracted at corpus build time), never passage echoes."""
    queries = []

    # Prefer the real-query bank extracted from the dataset
    query_file = config.DATA_DIR / f"queries_{lang_code}.jsonl"
    if query_file.exists():
        with open(query_file, "r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                q = rec.get("query", "")
                if len(q.split()) >= 3:
                    queries.append(q)
                if len(queries) >= count:
                    break
        if queries:
            return queries

    # Fallback: sample from corpus passages (only if real queries are unavailable)
    corpus_file = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    if corpus_file.exists():
        with open(corpus_file, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                if idx >= count:
                    break
                rec = json.loads(line)
                words = rec.get("text", "").split()[:6]
                if len(words) >= 3:
                    queries.append(" ".join(words))
    return queries


async def run_benchmark(total_queries: int = 500, generation_mode: str = "extractive"):
    print("\n" + "=" * 72)
    print(f"   HH GOA 2026 — BENCHMARK ({total_queries} QUERIES, {generation_mode.upper()} MODE)")
    print("=" * 72)

    orchestrator = get_orchestrator()
    queries_per_lang = total_queries // len(config.LANGUAGES)

    # Per-stage metrics
    stage_metrics = {
        "query_vector_embedding": [],
        "hybrid_faiss_bm25_retrieval": [],
        "textrank_context_synthesis": [],
        "guardrail_grounding_verification": [],
        "guardrail_t1_regex_safety": [],
        "guardrail_neural_dpi": [],
        "guardrail_neural_ipi": [],
        "guardrail_t3_intent_filter": [],
        "guardrail_t2_centroid_distance": [],
        "guardrail_chunk_safety_scan": [],
        "semantic_cache_lookup": [],
        "total_latency_ms": [],
        "retrieval_latency_ms": [],
    }

    # Per-language metrics
    lang_metrics = {lang: {"total": [], "retrieval": []} for lang in config.LANGUAGES}

    # Guardrail counters
    guardrail_stats = {
        "total_queries": 0,
        "declined": 0,
        "unsafe_blocked": 0,
        "off_topic_blocked": 0,
        "intent_blocked": 0,
        "low_grounding": 0,
        "cache_hits": 0,
        "cache_misses": 0,
        "answered": 0,
    }

    # Warmup (bypass cache)
    print("Warming up pipeline with 3 queries (cache bypass)...")
    for lang in config.LANGUAGES:
        await orchestrator.execute(QueryRequest(text="warmup test query", language_hint=lang), bypass_cache=True)

    print(f"\nExecuting {total_queries} benchmark queries across {config.LANGUAGES}...")

    for lang in config.LANGUAGES:
        queries = sample_queries_from_corpus(lang, queries_per_lang)
        print(f"  [{lang.upper()}] Benchmarking {len(queries)} queries...")

        for q_idx, q in enumerate(queries):
            # First pass: bypass cache to measure cold latency
            # Second pass (if same query): measure cache hit
            bypass = q_idx < len(queries) // 2
            req = QueryRequest(text=q, language_hint=lang, generation_mode=generation_mode)
            res = await orchestrator.execute(req, bypass_cache=bypass)

            guardrail_stats["total_queries"] += 1
            stage_metrics["total_latency_ms"].append(res.total_latency_ms)
            stage_metrics["retrieval_latency_ms"].append(res.retrieval_latency_ms)
            lang_metrics[lang]["total"].append(res.total_latency_ms)
            lang_metrics[lang]["retrieval"].append(res.retrieval_latency_ms)

            if res.is_declined:
                guardrail_stats["declined"] += 1
                reason = res.decline_reason or ""
                if "INJECTION" in reason or "TOXIC" in reason or "UNSAFE" in reason:
                    guardrail_stats["unsafe_blocked"] += 1
                elif "OFF_TOPIC" in reason:
                    guardrail_stats["off_topic_blocked"] += 1
                elif "INTENT" in reason:
                    guardrail_stats["intent_blocked"] += 1
                elif "GROUNDING" in reason:
                    guardrail_stats["low_grounding"] += 1
            else:
                guardrail_stats["answered"] += 1

            for st in res.stage_timings:
                if st.stage in stage_metrics:
                    stage_metrics[st.stage].append(st.ms)
                if st.stage == "semantic_cache_lookup":
                    if st.details and "HIT" in st.details:
                        guardrail_stats["cache_hits"] += 1
                    else:
                        guardrail_stats["cache_misses"] += 1

    # ============ Compute Percentiles ============
    percentiles = [50, 70, 90, 99, 100]
    results_table = {}

    for metric_name, values in stage_metrics.items():
        if values:
            arr = np.array(values)
            results_table[metric_name] = {
                f"P{p}": round(float(np.percentile(arr, p)), 2) for p in percentiles
            }
            results_table[metric_name]["Mean"] = round(float(np.mean(arr)), 2)

    # ============ Print Results ============
    print("\n" + "=" * 85)
    print(f"{'Stage / Metric':<38} | {'P50':<7} | {'P70':<7} | {'P90':<7} | {'P99':<7} | {'P100':<7} | {'Mean':<7}")
    print("-" * 85)
    for stage, pct in results_table.items():
        print(f"{stage:<38} | {pct['P50']:<7.2f} | {pct['P70']:<7.2f} | {pct['P90']:<7.2f} | {pct['P99']:<7.2f} | {pct['P100']:<7.2f} | {pct['Mean']:<7.2f}")
    print("=" * 85)

    # Per-language summary
    print("\n--- Per-Language Breakdown ---")
    for lang in config.LANGUAGES:
        lm = lang_metrics[lang]
        if lm["total"]:
            arr = np.array(lm["total"])
            print(f"  [{lang.upper()}] P50: {np.percentile(arr, 50):.2f}ms | P70: {np.percentile(arr, 70):.2f}ms | P100: {np.percentile(arr, 100):.2f}ms | Mean: {np.mean(arr):.2f}ms | Queries: {len(lm['total'])}")

    # Guardrail summary
    print(f"\n--- Guardrail & Cache Statistics ---")
    print(f"  Total Queries:    {guardrail_stats['total_queries']}")
    print(f"  Answered:         {guardrail_stats['answered']}")
    print(f"  Declined:         {guardrail_stats['declined']}")
    print(f"  Cache Hits:       {guardrail_stats['cache_hits']}")
    print(f"  Cache Misses:     {guardrail_stats['cache_misses']}")
    cache_total = guardrail_stats["cache_hits"] + guardrail_stats["cache_misses"]
    hit_rate = guardrail_stats["cache_hits"] / cache_total * 100 if cache_total > 0 else 0
    print(f"  Cache Hit Rate:   {hit_rate:.1f}%")

    # ============ Generate Markdown Report ============
    device = "CUDA GPU" if torch_available_cuda() else "CPU"
    report_md = f"""# HH Goa 2026 — Submission Latency Benchmark Report

**Date**: August 2026
**Target SLA**: Full pipeline `< 50ms` (spec requirement) | Cold Post-STT Pipeline `< 200ms` | Hallucination `0%`
**Dataset**: `ai4bharat/MSMARCO-XI` — REAL MS MARCO queries, all {len(config.LANGUAGES)} languages
**Generation Mode**: {generation_mode.upper()} (deterministic extractive TextRank synthesis — local, reproducible, sub-50ms SLA)
**Total Queries Evaluated**: {guardrail_stats['total_queries']} queries (real queries, not passage echoes)
**Hardware**: {device} execution

## Pipeline Latency Percentiles

| Pipeline Stage / Metric | P50 (ms) | P70 (ms) | P90 (ms) | P99 (ms) | P100 (ms) | Mean (ms) |
|:---|:---|:---|:---|:---|:---|:---|
| **Hybrid FAISS+BM25 Retrieval** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P50', 0):.2f}** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P70', 0):.2f}** | {results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P90', 0):.2f} | {results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P99', 0):.2f} | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P100', 0):.2f}** | {results_table.get('hybrid_faiss_bm25_retrieval', {}).get('Mean', 0):.2f} |
| Query Vector Embedding | {results_table.get('query_vector_embedding', {}).get('P50', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P70', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P90', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P99', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P100', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('Mean', 0):.2f} |
| TextRank Synthesis | {results_table.get('textrank_context_synthesis', {}).get('P50', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P70', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P90', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P99', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P100', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('Mean', 0):.2f} |
| Semantic Cache Lookup | {results_table.get('semantic_cache_lookup', {}).get('P50', 0):.2f} | {results_table.get('semantic_cache_lookup', {}).get('P70', 0):.2f} | {results_table.get('semantic_cache_lookup', {}).get('P90', 0):.2f} | {results_table.get('semantic_cache_lookup', {}).get('P99', 0):.2f} | {results_table.get('semantic_cache_lookup', {}).get('P100', 0):.2f} | {results_table.get('semantic_cache_lookup', {}).get('Mean', 0):.2f} |
| Guardrail Grounding Check | {results_table.get('guardrail_grounding_verification', {}).get('P50', 0):.2f} | {results_table.get('guardrail_grounding_verification', {}).get('P70', 0):.2f} | {results_table.get('guardrail_grounding_verification', {}).get('P90', 0):.2f} | {results_table.get('guardrail_grounding_verification', {}).get('P99', 0):.2f} | {results_table.get('guardrail_grounding_verification', {}).get('P100', 0):.2f} | {results_table.get('guardrail_grounding_verification', {}).get('Mean', 0):.2f} |
| **Total Post-STT Latency** | **{results_table.get('total_latency_ms', {}).get('P50', 0):.2f}** | **{results_table.get('total_latency_ms', {}).get('P70', 0):.2f}** | {results_table.get('total_latency_ms', {}).get('P90', 0):.2f} | {results_table.get('total_latency_ms', {}).get('P99', 0):.2f} | **{results_table.get('total_latency_ms', {}).get('P100', 0):.2f}** | {results_table.get('total_latency_ms', {}).get('Mean', 0):.2f} |

## Guardrail & Cache Statistics

| Metric | Value |
|:---|:---|
| Total Queries | {guardrail_stats['total_queries']} |
| Answered | {guardrail_stats['answered']} |
| Declined | {guardrail_stats['declined']} |
| Cache Hits | {guardrail_stats['cache_hits']} |
| Cache Misses | {guardrail_stats['cache_misses']} |
| Cache Hit Rate | {hit_rate:.1f}% |
"""

    # Per-language section
    report_md += "\n## Per-Language Latency Breakdown\n\n"
    report_md += "| Language | P50 (ms) | P70 (ms) | P100 (ms) | Mean (ms) | Queries |\n"
    report_md += "|:---|:---|:---|:---|:---|:---|\n"
    for lang in config.LANGUAGES:
        lm = lang_metrics[lang]
        if lm["total"]:
            arr = np.array(lm["total"])
            report_md += f"| **{lang.upper()}** | {np.percentile(arr, 50):.2f} | {np.percentile(arr, 70):.2f} | {np.percentile(arr, 100):.2f} | {np.mean(arr):.2f} | {len(lm['total'])} |\n"

    report_file = BASE_DIR / "LATENCY_REPORT.md"
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_md)
    print(f"\nGenerated benchmark report -> {report_file}")

    # Save raw JSON
    json_file = config.BENCHMARK_RESULTS_DIR / "benchmark_results.json"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump({
            "percentiles": {k: v for k, v in results_table.items()},
            "guardrail_stats": guardrail_stats,
            "per_language": {
                lang: {
                    "P50": round(float(np.percentile(lm["total"], 50)), 2) if lm["total"] else 0,
                    "P70": round(float(np.percentile(lm["total"], 70)), 2) if lm["total"] else 0,
                    "P100": round(float(np.percentile(lm["total"], 100)), 2) if lm["total"] else 0,
                    "Mean": round(float(np.mean(lm["total"])), 2) if lm["total"] else 0,
                    "count": len(lm["total"]),
                } for lang, lm in lang_metrics.items()
            },
        }, f, indent=2)
    print(f"Saved raw JSON -> {json_file}")


if __name__ == "__main__":
    count = 500 if len(sys.argv) <= 1 else int(sys.argv[1])
    mode = sys.argv[2] if len(sys.argv) > 2 else "extractive"
    asyncio.run(run_benchmark(count, mode))
