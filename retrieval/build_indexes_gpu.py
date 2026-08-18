"""
Master Day 2 Index Builder (GPU / CPU):
1. Batch encodes 150k passages across en, hi, mr using multilingual-e5-small.
2. Computes centroid vectors per language for off-topic guardrail.
3. Builds FAISS HNSW flat vector index per language.
4. Builds Indic BM25 sparse indexes.
5. Saves all artifacts to data/indexes/.
"""

import json
import sys
import time
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager
from retrieval.rerank import HybridBM25Index


def load_corpus(lang_code: str) -> list[dict]:
    corpus_path = config.DATA_DIR / f"corpus_{lang_code}.jsonl"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Missing corpus file: {corpus_path}. Run Day 1 build_corpus.py first.")
        
    records = []
    with open(corpus_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def build_all_indexes(batch_size: int = 512):
    start_total_t = time.perf_counter()
    embedder = get_embedder()
    faiss_mgr = get_index_manager()
    bm25_mgr = HybridBM25Index()
    
    centroids = {}
    
    print("\n=======================================================")
    print("      DAY 2: BATCH ENCODING & HYBRID FAISS INDEXING    ")
    print(f"      Device: {embedder.device.upper()} | Model: {config.EMBEDDING_MODEL_NAME}")
    print("=======================================================")
    
    for lang in config.LANGUAGES:
        idx_path = config.INDEX_DIR / f"passage_native_{lang}.faiss"
        bm25_path = config.INDEX_DIR / f"bm25_{lang}.pkl"
        if idx_path.exists() and bm25_path.exists():
            print(f"[{lang.upper()}] Indexes already exist — skipping (re-run with --rebuild to force)")
            continue

        lang_start_t = time.perf_counter()
        print(f"\n[{lang.upper()}] Loading corpus...")
        records = load_corpus(lang)
        passages = [r["text"] for r in records]
        
        print(f"[{lang.upper()}] Encoding {len(passages):,} passages in batches of {batch_size}...")
        embeddings = embedder.encode_passages(passages, batch_size=batch_size, show_progress=True)
        
        # Compute & save language centroid (mean embedding vector)
        centroid_vec = np.mean(embeddings, axis=0)
        # Normalize centroid
        centroid_vec = centroid_vec / np.linalg.norm(centroid_vec)
        centroids[lang] = centroid_vec.tolist()
        
        # Build FAISS HNSW Index
        faiss_mgr.build_hnsw_index(
            embeddings=embeddings,
            records=records,
            lang_code=lang,
            strategy_name="passage_native"
        )
        
        # Build BM25 Sparse Index (skip if already built — supports parallel builds)
        if (config.INDEX_DIR / f"bm25_{lang}.pkl").exists():
            print(f"[{lang.upper()}] BM25 index already exists — skipping")
        else:
            print(f"[{lang.upper()}] Building BM25 index...")
            bm25_mgr.build_bm25_index(records=records, lang_code=lang)
        
        elapsed_lang = time.perf_counter() - lang_start_t
        print(f"[{lang.upper()}] Completed in {elapsed_lang:.1f}s")
        
    # Save Centroids
    centroids_path = config.INDEX_DIR / "centroids.json"
    with open(centroids_path, "w", encoding="utf-8") as f:
        json.dump(centroids, f)
    print(f"\nSaved off-topic centroids -> {centroids_path}")
    
    total_elapsed = time.perf_counter() - start_total_t
    print(f"\n=======================================================")
    print(f"STATUS: Day 2 Indexing Complete in {total_elapsed:.1f}s!")
    print(f"Artifacts saved in: {config.INDEX_DIR}")
    print("=======================================================")


if __name__ == "__main__":
    b_size = 256 if len(sys.argv) <= 1 else int(sys.argv[1])
    build_all_indexes(batch_size=b_size)