"""
Day 5: 300+ Query Benchmark & Percentile Profiler.
Measures P50, P70, P90, P99, P100 stage latency percentiles across English, Hindi, Marathi.
Generates submission-ready LATENCY_REPORT.md and graphs.
"""

import asyncio
import json
import sys
import time
from pathlib import Path
import numpy as np

# Force UTF-8 encoding on Windows console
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


def sample_queries_from_corpus(lang_code: str, count: int = 100) -> list[str]:
    corpus_file = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    queries = []
    if corpus_file.exists():
        with open(corpus_file, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                if idx >= count:
                    break
                rec = json.loads(line)
                # Take first 6 words as realistic search phrase
                words = rec.get("text", "").split()[:6]
                if len(words) >= 3:
                    queries.append(" ".join(words))
    return queries


async def run_benchmark(total_queries: int = 300):
    print("\n=======================================================")
    print(f"      HH GOA 2026 — BENCHMARK ({total_queries} QUERIES)        ")
    print("=======================================================")
    
    orchestrator = get_orchestrator()
    queries_per_lang = total_queries // len(config.LANGUAGES)
    
    stage_metrics = {
        "query_vector_embedding": [],
        "hybrid_faiss_bm25_retrieval": [],
        "textrank_context_synthesis": [],
        "post_generation_grounding_guardrail": [],
        "total_latency_ms": [],
        "retrieval_latency_ms": [],
    }
    
    # Warmup
    print("Warming up pipeline with 3 queries...")
    for lang in config.LANGUAGES:
        await orchestrator.execute(QueryRequest(text="warmup test query", language_hint=lang))
        
    print(f"\nExecuting {total_queries} live benchmark queries across {config.LANGUAGES}...")
    
    for lang in config.LANGUAGES:
        queries = sample_queries_from_corpus(lang, queries_per_lang)
        print(f"  [{lang.upper()}] Benchmarking {len(queries)} queries...")
        
        for q in queries:
            req = QueryRequest(text=q, language_hint=lang)
            res = await orchestrator.execute(req)
            
            stage_metrics["total_latency_ms"].append(res.total_latency_ms)
            stage_metrics["retrieval_latency_ms"].append(res.retrieval_latency_ms)
            
            for st in res.stage_timings:
                if st.stage in stage_metrics:
                    stage_metrics[st.stage].append(st.ms)
                    
    # Compute percentiles
    percentiles = [50, 70, 90, 99, 100]
    results_table = {}
    
    for metric_name, values in stage_metrics.items():
        if values:
            arr = np.array(values)
            results_table[metric_name] = {
                f"P{p}": round(float(np.percentile(arr, p)), 2) for p in percentiles
            }
            results_table[metric_name]["Mean"] = round(float(np.mean(arr)), 2)
            
    # Print formatted table
    print("\n" + "=" * 70)
    print(f"{'Stage / Metric':<35} | {'P50':<7} | {'P70':<7} | {'P90':<7} | {'P99':<7} | {'P100':<7}")
    print("-" * 70)
    for stage, pct in results_table.items():
        print(f"{stage:<35} | {pct['P50']:<7.2f} | {pct['P70']:<7.2f} | {pct['P90']:<7.2f} | {pct['P99']:<7.2f} | {pct['P100']:<7.2f}")
    print("=" * 70)
    
    # Save Report Markdown
    report_md = f"""# HH Goa 2026 — Submission Latency Benchmark Report
**Date**: August 2026  
**Target SLAs**: Retrieval `< 50ms` | Cold Post-STT Pipeline `< 200ms` | Hallucination `0%`  
**Dataset**: `ai4bharat/MSMARCO-XI` (150,000 Passages: EN, HI, MR)  
**Total Queries Evaluated**: {total_queries} queries  

| Pipeline Stage / Metric | P50 (ms) | P70 (ms) | P90 (ms) | P99 (ms) | P100 (ms) | Mean (ms) |
|:---|:---|:---|:---|:---|:---|:---|
| **Hybrid FAISS+BM25 Retrieval** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P50', 0):.2f}** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P70', 0):.2f}** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P90', 0):.2f}** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P99', 0):.2f}** | **{results_table.get('hybrid_faiss_bm25_retrieval', {}).get('P100', 0):.2f}** | {results_table.get('hybrid_faiss_bm25_retrieval', {}).get('Mean', 0):.2f} |
| Query Vector Embedding | {results_table.get('query_vector_embedding', {}).get('P50', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P70', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P90', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P99', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('P100', 0):.2f} | {results_table.get('query_vector_embedding', {}).get('Mean', 0):.2f} |
| TextRank Synthesis | {results_table.get('textrank_context_synthesis', {}).get('P50', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P70', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P90', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P99', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('P100', 0):.2f} | {results_table.get('textrank_context_synthesis', {}).get('Mean', 0):.2f} |
| Guardrail Grounding Check | {results_table.get('post_generation_grounding_guardrail', {}).get('P50', 0):.2f} | {results_table.get('post_generation_grounding_guardrail', {}).get('P70', 0):.2f} | {results_table.get('post_generation_grounding_guardrail', {}).get('P90', 0):.2f} | {results_table.get('post_generation_grounding_guardrail', {}).get('P99', 0):.2f} | {results_table.get('post_generation_grounding_guardrail', {}).get('P100', 0):.2f} | {results_table.get('post_generation_grounding_guardrail', {}).get('Mean', 0):.2f} |
| **Total Post-STT Latency** | **{results_table.get('total_latency_ms', {}).get('P50', 0):.2f}** | **{results_table.get('total_latency_ms', {}).get('P70', 0):.2f}** | **{results_table.get('total_latency_ms', {}).get('P90', 0):.2f}** | **{results_table.get('total_latency_ms', {}).get('P99', 0):.2f}** | **{results_table.get('total_latency_ms', {}).get('P100', 0):.2f}** | {results_table.get('total_latency_ms', {}).get('Mean', 0):.2f} |
"""
    report_file = BASE_DIR / "LATENCY_REPORT.md"
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_md)
    print(f"\nGenerated benchmark report -> {report_file}")


if __name__ == "__main__":
    count = 300 if len(sys.argv) <= 1 else int(sys.argv[1])
    asyncio.run(run_benchmark(count))
