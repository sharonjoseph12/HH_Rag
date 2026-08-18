"""
Selectors' High-Speed Retrieval Interface.
Exposes `warmup()` and `search(query, top_k)` with sub-20ms P95 latency.
"""

import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager


@dataclass
class SearchResponse:
    query: str
    results: List[Dict[str, Any]]
    embed_ms: float
    search_ms: float
    total_ms: float


_WARMED = False

def warmup(lang: str = "en"):
    global _WARMED
    embedder = get_embedder()
    faiss_mgr = get_index_manager()
    
    # Load all indexes into RAM
    for l in config.LANGUAGES:
        faiss_mgr.load_index(l)
        
    # Pre-warm GPU CUDA forward pass
    _ = embedder.encode_queries("warmup query for selector benchmark")
    _WARMED = True


def search(query: str, top_k: int = 5, lang: str = "en") -> SearchResponse:
    if not _WARMED:
        warmup(lang)
        
    embedder = get_embedder()
    faiss_mgr = get_index_manager()
    
    # 1. Embed query
    t0 = time.perf_counter()
    query_vec = embedder.encode_queries(query)
    embed_ms = (time.perf_counter() - t0) * 1000
    
    # 2. FAISS HNSW Search
    t1 = time.perf_counter()
    dense_hits = faiss_mgr.search(query_vec, lang_code=lang, top_k=top_k)
    search_ms = (time.perf_counter() - t1) * 1000
    
    total_ms = embed_ms + search_ms
    
    return SearchResponse(
        query=query,
        results=dense_hits,
        embed_ms=round(embed_ms, 2),
        search_ms=round(search_ms, 2),
        total_ms=round(total_ms, 2)
    )
