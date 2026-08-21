"""
BM25-only index builder — fits FastInvertedBM25 for the given languages
using pure CPU, so the GPU index builder can focus on embedding + FAISS.
Languages are processed sequentially and existing indexes are skipped.

Usage:
    python -m data_pipeline.build_bm25_only gu kn ml ne or pa sa ta
"""

import json
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from retrieval.rerank import HybridBM25Index


def build_one(lang_code: str) -> None:
    corpus_path = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    out_path = config.INDEX_DIR / f"bm25_{lang_code}.pkl"
    if out_path.exists():
        print(f"[{lang_code.upper()}] already exists — skipping")
        return
    records = []
    with open(corpus_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    t0 = time.perf_counter()
    print(f"[{lang_code.upper()}] fitting BM25 over {len(records):,} records...", flush=True)
    HybridBM25Index().build_bm25_index(records=records, lang_code=lang_code)
    print(f"[{lang_code.upper()}] done in {time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    langs = sys.argv[1:] or config.LANGUAGES
    for lang in langs:
        build_one(lang)
