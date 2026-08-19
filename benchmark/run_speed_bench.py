"""
HH Goa 2026 â€” High-Throughput Speed Benchmark (Queries / Second).

Measures how many queries the full pipeline sustains per second across languages
with the semantic cache active (production fast-path behavior).

Usage:
    python -m benchmark.run_speed_bench [queries_per_lang]
"""

import asyncio
import json
import sys
import time
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.orchestrator import get_orchestrator
from pipeline.schemas import QueryRequest


def load_queries(lang: str, n: int) -> list[str]:
    qp = config.DATA_DIR / f"queries_{lang}.jsonl"
    out = []
    if qp.exists():
        with open(qp, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    out.append(json.loads(line).get("query", ""))
                if len(out) >= n:
                    break
    if not out:
        out = ["What is artificial intelligence?"] * n
    return out


async def run_bench(per_lang: int = 50):
    print("\n" + "=" * 72)
    print(f"   HIGH-THROUGHPUT SPEED BENCHMARK â€” {len(config.LANGUAGES)} LANGUAGES")
    print("=" * 72)

    orchestrator = get_orchestrator()
    total_queries = 0
    total_time = 0.0
    all_latencies = []
    lang_summary = {}

    for lang in config.LANGUAGES:
        queries = load_queries(lang, per_lang)
        t0 = time.perf_counter()
        latencies = []
        for q in queries:
            resp = await orchestrator.execute(QueryRequest(text=q, language_hint=lang, generation_mode="extractive"))
            latencies.append(resp.total_latency_ms)
        elapsed = time.perf_counter() - t0
        total_queries += len(queries)
        total_time += elapsed
        all_latencies.extend(latencies)
        qps = len(queries) / elapsed if elapsed > 0 else 0.0
        lang_summary[lang] = {
            "queries": len(queries),
            "qps": round(qps, 1),
            "p50": round(float(np.percentile(latencies, 50)), 2) if latencies else 0.0,
            "p99": round(float(np.percentile(latencies, 99)), 2) if latencies else 0.0,
        }
        print(f"[{lang.upper():<3}] q={len(queries):<4} QPS={qps:>6.1f}  P50={lang_summary[lang]['p50']:>7.2f}ms  "
              f"P99={lang_summary[lang]['p99']:>7.2f}ms")

    overall_qps = total_queries / total_time if total_time > 0 else 0.0
    arr = np.array(all_latencies)
    print("\n" + "=" * 72)
    print(f"TOTAL: {total_queries} queries in {total_time:.2f}s")
    print(f"OVERALL THROUGHPUT: {overall_qps:.1f} queries/second")
    print(f"P50={np.percentile(arr, 50):.2f}ms  P70={np.percentile(arr, 70):.2f}ms  "
          f"P90={np.percentile(arr, 90):.2f}ms  P99={np.percentile(arr, 99):.2f}ms  P100={arr.max():.2f}ms")
    print("=" * 72)


if __name__ == "__main__":
    n = 50 if len(sys.argv) <= 1 else int(sys.argv[1])
    asyncio.run(run_bench(n))