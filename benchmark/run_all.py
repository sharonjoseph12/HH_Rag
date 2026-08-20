"""
run_all.py - One-command benchmark suite for the VAANI submission.

Runs every benchmark in dependency order and regenerates the report docs,
so reviewers can reproduce ALL numbers from a single command:

    python -m benchmark.run_all                 # full suite (speed + accuracy + quality)
    python -m benchmark.run_all --speed-only    # speed-mode SLA benchmarks (no API keys needed)
    python -m benchmark.run_all --skip-accuracy # skip LLM/accuracy runs (needs Groq key)

Benchmarks:
  1. benchmark_300 (extractive)   -> LATENCY_REPORT.md       (speed-mode SLA: P50/P70/P100)
  2. run_cold_start_bench         -> cold_start_benchmark.md (15-lang cold SLA)
  3. run_speed_bench              -> throughput QPS
  4. ablation_chunking            -> ablation_chunking_report.md (chunking strategy ablation)
  5. benchmark_llm                -> accuracy-mode latency   (requires GROQ_API_KEY)
  6. rag_eval                     -> rag_eval_report.md      (MRR/Recall/Faithfulness)
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def run(cmd: str, args: list[str]) -> None:
    label = f"python -m {cmd} {' '.join(args)}"
    print(f"\n{'=' * 72}\n>> {label}\n{'=' * 72}")
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-m", cmd, *args],
        cwd=str(BASE_DIR),
    )
    dt = time.perf_counter() - t0
    if proc.returncode != 0:
        print(f"\n[run_all] FAILED ({dt:.0f}s): {label}")
        sys.exit(proc.returncode)
    print(f"\n[run_all] OK ({dt:.0f}s): {label}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full VAANI benchmark suite.")
    parser.add_argument("--speed-only", action="store_true",
                        help="Only the speed-mode SLA benchmarks (no API keys required).")
    parser.add_argument("--skip-accuracy", action="store_true",
                        help="Skip accuracy-mode + quality benchmarks (need GROQ_API_KEY).")
    parser.add_argument("--speed-count", type=int, default=495,
                        help="Queries for the speed-mode latency benchmark (default 495 = 33/lang).")
    args = parser.parse_args()

    # Speed-mode SLA benchmarks (no API keys, fully reproducible)
    run("benchmark.benchmark_300", [str(args.speed_count), "extractive"])
    run("benchmark.run_cold_start_bench", [])
    run("benchmark.run_speed_bench", ["200"])
    run("benchmark.ablation_chunking", ["20", "3000"])

    if not (args.speed_only or args.skip_accuracy):
        # Accuracy mode (Groq LLM) + RAG quality
        run("benchmark.benchmark_llm", ["8", "en,hi,ta,bn"])
        run("benchmark.rag_eval", ["30"])

    print("\n[OK] Full benchmark suite complete. Reports:")
    for p in ["LATENCY_REPORT.md", "rag_eval_report.md",
              "benchmark/results/cold_start_benchmark.md",
              "benchmark/results/ablation_chunking_report.md"]:
        if (BASE_DIR / p).exists():
            print(f"   - {p}")


if __name__ == "__main__":
    main()