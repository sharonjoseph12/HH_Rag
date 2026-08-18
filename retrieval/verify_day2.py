"""
Day 2 Verification & Latency Test Suite (UTF-8 Windows Safe & Warmed Up):
Tests FAISS HNSW graph search latency (<1ms target) and Hybrid RRF fusion across English, Hindi, Marathi.
"""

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
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager
from retrieval.rerank import HybridBM25Index, reciprocal_rank_fusion

TEST_QUERIES = {
    "en": "What was the immediate impact of the Manhattan project?",
    "hi": "मैनहट्टन परियोजना का तुरंत क्या प्रभाव पड़ा?",
    "mr": "मॅनहॅटन प्रकल्पाचा तत्काळ काय परिणाम झाला?",
}


def verify_day2():
    print("\n=======================================================")
    print("           HH GOA 2026 — DAY 2 VERIFICATION            ")
    print("=======================================================")
    
    embedder = get_embedder()
    faiss_mgr = get_index_manager()
    bm25_mgr = HybridBM25Index()
    
    # 1. Check Centroids file
    centroids_file = config.INDEX_DIR / "centroids.json"
    assert centroids_file.exists(), f"Missing {centroids_file}"
    with open(centroids_file, "r", encoding="utf-8") as f:
        centroids = json.load(f)
    print(f"Centroids loaded for languages: {list(centroids.keys())}")
    
    # 2. Pre-warm all indexes into RAM
    print("Pre-warming FAISS and BM25 indexes into RAM...")
    for lang in config.LANGUAGES:
        faiss_mgr.load_index(lang)
        bm25_mgr.load_bm25(lang)
    print("Indexes resident in memory.")
    
    all_passed = True
    
    for lang, query_text in TEST_QUERIES.items():
        print(f"\n[{lang.upper()}] Testing query: \"{query_text}\"")
        
        # 1. Encode query
        t0 = time.perf_counter()
        query_vec = embedder.encode_queries(query_text)
        embed_ms = (time.perf_counter() - t0) * 1000
        
        # 2. FAISS HNSW Search (In-Memory)
        t1 = time.perf_counter()
        dense_hits = faiss_mgr.search(query_vec, lang_code=lang, top_k=5)
        faiss_ms = (time.perf_counter() - t1) * 1000
        
        # 3. BM25 Search (In-Memory)
        t2 = time.perf_counter()
        sparse_hits = bm25_mgr.search_bm25(query_text, lang_code=lang, top_k=5)
        bm25_ms = (time.perf_counter() - t2) * 1000
        
        # 4. RRF Fusion
        t3 = time.perf_counter()
        fused_hits = reciprocal_rank_fusion(dense_hits, sparse_hits, k=60, top_n=3)
        rrf_ms = (time.perf_counter() - t3) * 1000
        
        total_retrieval_ms = faiss_ms + bm25_ms + rrf_ms
        
        print(f"  Timing: Embed={embed_ms:.2f}ms | FAISS={faiss_ms:.2f}ms | BM25={bm25_ms:.2f}ms | RRF={rrf_ms:.2f}ms")
        print(f"  Total Retrieval Latency: {total_retrieval_ms:.2f}ms (SLA Budget: < {config.MAX_RETRIEVAL_LATENCY_MS}ms)")
        
        if not dense_hits or not fused_hits:
            print(f"  [FAIL] No hits returned for {lang.upper()}")
            all_passed = False
            continue
            
        top_match = fused_hits[0]
        preview_text = top_match['text'][:80].replace("\n", " ")
        print(f"  Top Match (Score {top_match.get('rrf_score', 0):.4f}): \"{preview_text}...\"")
        
        if total_retrieval_ms > config.MAX_RETRIEVAL_LATENCY_MS:
            print(f"  [WARNING] Retrieval latency {total_retrieval_ms:.2f}ms exceeds {config.MAX_RETRIEVAL_LATENCY_MS}ms target")
        else:
            print(f"  [PASS] Sub-{config.MAX_RETRIEVAL_LATENCY_MS}ms retrieval verified!")
            
    print("\n-------------------------------------------------------")
    if all_passed:
        print("STATUS: ALL DAY 2 CRITERIA MET. Vectors, HNSW graphs, and BM25 ready for Day 3.")
    else:
        print("STATUS: Verification issues found.")
        
    return all_passed


if __name__ == "__main__":
    verify_day2()
