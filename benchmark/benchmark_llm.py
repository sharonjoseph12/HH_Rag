"""
HH Goa 2026 — Accuracy Mode (Groq LLM Hybrid Synthesis) Latency Benchmark.

Measures end-to-end latency when the pipeline synthesizes answers with the Groq
LLM (hybrid generation mode) — the default the end-user experiences in the UI.
Complements `benchmark_300.py`, which proves the sub-50ms SPEED mode.

Usage:
    python -m benchmark.benchmark_llm [queries_per_lang] [lang,...]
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


def sample_queries(lang_code: str, count: int) -> list[str]:
    queries = []
    qf = config.DATA_DIR / f"queries_{lang_code}.jsonl"
    if qf.exists():
        with open(qf, "r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                q = rec.get("query", "")
                if len(q.split()) >= 3:
                    queries.append(q)
                if len(queries) >= count:
                    break
    return queries


async def run_llm_bench(queries_per_lang: int = 10, langs=None):
    print("\n" + "=" * 72)
    print(f"   HH GOA 2026 — LLM ACCURACY-MODE LATENCY BENCHMARK")
    print(f"   Model: {config.GROQ_MODEL} | queries/lang: {queries_per_lang}")
    print("=" * 72)

    orchestrator = get_orchestrator()
    selected = langs or config.LANGUAGES

    per_lang = {}
    totals = []
    answered, declined = 0, 0

    for lang in selected:
        queries = sample_queries(lang, queries_per_lang)
        latencies = []
        for q in queries:
            req = QueryRequest(text=q, language_hint=lang, generation_mode="hybrid")
            res = await orchestrator.execute(req, bypass_cache=True)
            latencies.append(res.total_latency_ms)
            totals.append(res.total_latency_ms)
            if res.is_declined:
                declined += 1
            else:
                answered += 1

        arr = np.array(latencies)
        per_lang[lang] = {
            "P50": round(float(np.percentile(arr, 50)), 2) if len(arr) else 0,
            "P90": round(float(np.percentile(arr, 90)), 2) if len(arr) else 0,
            "Mean": round(float(np.mean(arr)), 2) if len(arr) else 0,
            "count": len(arr),
        }
        print(f"  [{lang.upper()}] P50 {per_lang[lang]['P50']:>8.2f}ms | P90 {per_lang[lang]['P90']:>8.2f}ms | Mean {per_lang[lang]['Mean']:>8.2f}ms | n={len(arr)}")

    tall = np.array(totals) if totals else np.array([0])
    print("\n" + "=" * 72)
    print(f"  LLM-MODE TOTAL: P50 {np.percentile(tall, 50):.2f}ms | P70 {np.percentile(tall, 70):.2f}ms | P90 {np.percentile(tall, 90):.2f}ms | Mean {np.mean(tall):.2f}ms")
    print(f"  Answered: {answered} | Declined: {declined}")
    print("=" * 72)

    out = config.BENCHMARK_RESULTS_DIR / "benchmark_llm.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "model": config.GROQ_MODEL,
            "generation_mode": "hybrid",
            "per_language": per_lang,
            "total": {
                "P50": round(float(np.percentile(tall, 50)), 2),
                "P70": round(float(np.percentile(tall, 70)), 2),
                "P90": round(float(np.percentile(tall, 90)), 2),
                "Mean": round(float(np.mean(tall)), 2),
                "answered": answered,
                "declined": declined,
            },
        }, f, indent=2)
    print(f"Saved -> {out}")


if __name__ == "__main__":
    n = 10 if len(sys.argv) <= 1 else int(sys.argv[1])
    langs = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    asyncio.run(run_llm_bench(n, langs))
