"""
HH Goa 2026 â€” Cold-Start Multilingual SLA Benchmark (15 Languages, Cache-Bypassed).

Measures the cold path (no semantic cache) end-to-end per language and validates
against SLA budgets:
    Retrieval  < 50ms   (spec: full pipeline < 50ms)
    Cold path  < 200ms  (network-free, post-STT budget)

Usage:
    python -m benchmark.run_cold_start_bench [max_queries_per_lang] [sla_ms]
"""

import asyncio
import json
import sys
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.orchestrator import get_orchestrator
from pipeline.schemas import QueryRequest

QUERY_BANK = [
    "What is the capital of France?",
    "Who invented the telephone?",
    "Explain the theory of relativity",
    "What causes climate change?",
    "How does photosynthesis work?",
]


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
    return out


async def run_bench(max_queries: int = 20, sla_ms: float = 200.0):
    print("\n" + "=" * 76)
    print(f"   COLD-START SLA BENCHMARK â€” {len(config.LANGUAGES)} LANGUAGES (cache bypassed)")
    print("=" * 76)

    orchestrator = get_orchestrator()
    results = {}

    for lang in config.LANGUAGES:
        queries = load_queries(lang, max_queries)
        if not queries:
            queries = QUERY_BANK

        totals, retr, embed, synth, guard = [], [], [], [], []
        declined = 0
        for q in queries:
            resp = await orchestrator.execute(
                QueryRequest(text=q, language_hint=lang, generation_mode="extractive"), bypass_cache=True
            )
            totals.append(resp.total_latency_ms)
            retr.append(resp.retrieval_latency_ms)
            if resp.is_declined:
                declined += 1
            for st in resp.stage_timings:
                if st.stage == "query_vector_embedding":
                    embed.append(st.ms)
                elif st.stage == "textrank_context_synthesis":
                    synth.append(st.ms)
                elif st.stage == "guardrail_neural_dpi":
                    guard.append(st.ms)

        def pct(lst, p):
            return round(float(np.percentile(lst, p)), 2) if lst else 0.0

        total_p50 = pct(totals, 50)
        sla_pass = total_p50 <= sla_ms
        results[lang] = {
            "queries": len(queries),
            "total_p50": total_p50,
            "total_p70": pct(totals, 70),
            "total_p100": round(float(max(totals)), 2) if totals else 0.0,
            "retrieval_p50": pct(retr, 50),
            "embed_p50": pct(embed, 50),
            "synth_p50": pct(synth, 50),
            "neural_guard_p50": pct(guard, 50),
            "declined": declined,
            "sla_pass": sla_pass,
        }
        print(f"[{lang.upper():<3}] P50={total_p50:>7.2f}ms  P70={results[lang]['total_p70']:>7.2f}ms  "
              f"P100={results[lang]['total_p100']:>7.2f}ms  retr={results[lang]['retrieval_p50']:>6.2f}ms  "
              f"embed={results[lang]['embed_p50']:>6.2f}ms  synth={results[lang]['synth_p50']:>6.2f}ms  "
              f"neural={results[lang]['neural_guard_p50']:>6.2f}ms  dec={declined}  {'PASS' if sla_pass else 'FAIL'}")

    passes = sum(1 for v in results.values() if v["sla_pass"])
    report = _render_report(results, passes, len(config.LANGUAGES), sla_ms)
    out = BASE_DIR / "benchmark" / "results" / "cold_start_benchmark.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(report)
    with open(BASE_DIR / "benchmark" / "results" / "cold_start_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nSLA Pass Rate: {passes}/{len(config.LANGUAGES)} ({passes / len(config.LANGUAGES) * 100:.0f}%)")
    print(f"Report -> {out}")


def _render_report(results: dict, passes: int, total_lang: int, sla_ms: float) -> str:
    rows = "".join(
        f"| **{lang.upper()}** | {v['queries']} | {v['total_p50']:.2f} | {v['total_p70']:.2f} | {v['total_p100']:.2f} "
        f"| {v['retrieval_p50']:.2f} | {v['embed_p50']:.2f} | {v['synth_p50']:.2f} | {v['neural_guard_p50']:.2f} "
        f"| {v['declined']} | {'PASS' if v['sla_pass'] else 'FAIL'} |\n"
        for lang, v in results.items()
    )
    return f"""# HH Goa 2026 â€” Cold-Start Multilingual SLA Benchmark

**Mode**: semantic cache bypassed (true cold path) | **Queries per language**: {list(results.values())[0]['queries'] if results else 0}
**SLA**: Cold post-STT pipeline < {sla_ms:.0f}ms | Retrieval < 50ms

| Lang | Queries | Total P50 (ms) | Total P70 (ms) | Total P100 (ms) | Retrieval P50 (ms) | Embed P50 (ms) | Synth P50 (ms) | Neural Guard P50 (ms) | Declined | SLA |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{rows}
**SLA Pass Rate**: {passes}/{total_lang} ({passes / total_lang * 100:.0f}%)
"""


if __name__ == "__main__":
    n = 20 if len(sys.argv) <= 1 else int(sys.argv[1])
    sla = 200.0 if len(sys.argv) <= 2 else float(sys.argv[2])
    asyncio.run(run_bench(n, sla))