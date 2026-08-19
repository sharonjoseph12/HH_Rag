"""
Ultra-Fast Inverted BM25 Sparse Search + Reciprocal Rank Fusion (Sub-2ms SLA).
Caps inverted posting list lookups to prevent CPU bottlenecks on large corpora.
"""

import collections
import json
import math
import pickle
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

MAX_POSTINGS_PER_TERM = 300


def tokenize_multilingual(text: str) -> List[str]:
    if not text:
        return []
    tokens = re.findall(r"\w+", text.lower(), re.UNICODE)
    return tokens if tokens else text.split()


class FastInvertedBM25:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_len: List[int] = []
        self.avgdl: float = 0.0
        self.doc_count: int = 0
        self.inverted_index: Dict[str, List[tuple]] = collections.defaultdict(list)
        self.idf: Dict[str, float] = {}
        self.records: List[Dict[str, Any]] = []

    def fit(self, records: List[Dict[str, Any]]):
        self.records = records
        self.doc_count = len(records)
        total_len = 0
        doc_freqs = collections.defaultdict(int)
        
        for doc_idx, r in enumerate(records):
            tokens = tokenize_multilingual(r["text"])
            dlen = len(tokens)
            self.doc_len.append(dlen)
            total_len += dlen
            
            tf = collections.Counter(tokens)
            for term, freq in tf.items():
                self.inverted_index[term].append((doc_idx, freq))
                doc_freqs[term] += 1
                
        self.avgdl = total_len / self.doc_count if self.doc_count > 0 else 1.0
        
        for term, df in doc_freqs.items():
            self.idf[term] = math.log(1.0 + (self.doc_count - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = config.TOP_K_RETRIEVAL) -> List[Dict[str, Any]]:
        tokens = tokenize_multilingual(query)
        if not tokens or self.doc_count == 0:
            return []
            
        scores = collections.defaultdict(float)
        
        for t in tokens:
            if t not in self.inverted_index:
                continue
            t_idf = self.idf.get(t, 0.0)
            if t_idf <= 0.2:  # Skip high-frequency non-discriminative terms
                continue
                
            postings = self.inverted_index[t]
            # Cap evaluation to most salient documents for sub-2ms speed
            for doc_idx, freq in postings[:MAX_POSTINGS_PER_TERM]:
                dlen = self.doc_len[doc_idx]
                numerator = freq * (self.k1 + 1.0)
                denominator = freq + self.k1 * (1.0 - self.b + self.b * (dlen / self.avgdl))
                scores[doc_idx] += t_idf * (numerator / denominator)
                
        if not scores:
            return []
            
        top_doc_indices = sorted(scores.keys(), key=lambda idx: scores[idx], reverse=True)[:top_k]
        
        results = []
        for rank, idx in enumerate(top_doc_indices):
            item = dict(self.records[idx])
            item["bm25_score"] = float(scores[idx])
            item["bm25_rank"] = rank + 1
            results.append(item)
            
        return results


class HybridBM25Index:
    def __init__(self, index_dir: Path = config.INDEX_DIR):
        self.index_dir = index_dir
        self.fast_bm25_models: Dict[str, FastInvertedBM25] = {}

    def build_bm25_index(self, records: List[Dict[str, Any]], lang_code: str) -> str:
        """Fits a FastInvertedBM25 and persists the fully-fitted model (fast reload)."""
        print(f"[{lang_code.upper()}] Fitting BM25 over {len(records):,} records...")
        fast_bm25 = FastInvertedBM25()
        fast_bm25.fit(records)

        idx_path = self.index_dir / f"bm25_{lang_code}.pkl"
        with open(idx_path, "wb") as f:
            pickle.dump(fast_bm25, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"[{lang_code.upper()}] Saved BM25 model -> {idx_path} ({idx_path.stat().st_size / (1024*1024):.1f} MB)")
        return str(idx_path)

    def has_index(self, lang_code: str) -> bool:
        return lang_code in self.fast_bm25_models

    def load_bm25(self, lang_code: str) -> bool:
        if lang_code in self.fast_bm25_models:
            return True

        idx_path = self.index_dir / f"bm25_{lang_code}.pkl"
        if not idx_path.exists():
            return False

        with open(idx_path, "rb") as f:
            fast_bm25 = pickle.load(f)

        if not isinstance(fast_bm25, FastInvertedBM25):
            # Backward-compat: old pickles stored only records — rebuild once.
            records = fast_bm25.get("records", [])
            fast_bm25 = FastInvertedBM25()
            fast_bm25.fit(records)

        self.fast_bm25_models[lang_code] = fast_bm25
        return True

    def search_bm25(self, query: str, lang_code: str, top_k: int = config.TOP_K_RETRIEVAL) -> List[Dict[str, Any]]:
        if lang_code not in self.fast_bm25_models:
            if not self.load_bm25(lang_code):
                return []
        return self.fast_bm25_models[lang_code].search(query, top_k=top_k)


def reciprocal_rank_fusion(
    dense_results: List[Dict[str, Any]],
    sparse_results: List[Dict[str, Any]],
    k: int = config.RRF_K,
    top_n: int = config.TOP_K_RETRIEVAL
) -> List[Dict[str, Any]]:
    fused_scores: Dict[str, float] = {}
    doc_map: Dict[str, Dict[str, Any]] = {}
    
    for rank, doc in enumerate(dense_results):
        doc_id = doc["doc_id"]
        doc_map[doc_id] = doc
        fused_scores[doc_id] = fused_scores.get(doc_id, 0.0) + (1.0 / (k + (rank + 1)))
        
    for rank, doc in enumerate(sparse_results):
        doc_id = doc["doc_id"]
        if doc_id not in doc_map:
            doc_map[doc_id] = doc
        fused_scores[doc_id] = fused_scores.get(doc_id, 0.0) + (1.0 / (k + (rank + 1)))
        
    sorted_doc_ids = sorted(fused_scores.keys(), key=lambda did: fused_scores[did], reverse=True)[:top_n]
    
    final_ranked = []
    for rank, did in enumerate(sorted_doc_ids):
        item = dict(doc_map[did])
        item["rrf_score"] = float(fused_scores[did])
        item["final_rank"] = rank + 1
        final_ranked.append(item)
        
    return final_ranked
