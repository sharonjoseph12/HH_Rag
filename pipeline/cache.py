"""
Semantic LRU Cache — Sub-0.5ms Fast Path for Repeated/Similar Queries.
Caches full QueryResponse objects keyed by query embedding cosine proximity.
"""

import collections
import time
from typing import Any, Dict, Optional, Tuple
import numpy as np


class SemanticCache:
    """
    LRU cache that matches queries by cosine similarity of embeddings.
    Cache hit threshold: cosine_sim >= 0.95 (near-duplicate queries).
    """

    def __init__(self, max_size: int = 1000, similarity_threshold: float = 0.92):
        self.max_size = max_size
        self.similarity_threshold = similarity_threshold
        # OrderedDict for LRU eviction
        self._cache: collections.OrderedDict[str, Dict[str, Any]] = collections.OrderedDict()
        self._embeddings: collections.OrderedDict[str, np.ndarray] = collections.OrderedDict()
        self._langs: collections.OrderedDict[str, str] = collections.OrderedDict()
        # Stats
        self.hits = 0
        self.misses = 0

    def _make_key(self, query_text: str) -> str:
        return query_text.strip().lower()

    def lookup(self, query_vec: np.ndarray, query_text: str = "", lang: str = "") -> Optional[Dict[str, Any]]:
        """
        Check if a semantically similar query exists in cache.
        Language-aware: a cached answer is only returned for the SAME language,
        so a Hindi user never receives a Bengali-script answer (and vice versa).
        Returns cached response dict or None.
        """
        if not self._embeddings:
            self.misses += 1
            return None

        if query_vec.ndim > 1:
            query_vec = query_vec[0]

        # Vectorized cosine similarity against all cached embeddings
        cached_keys = list(self._embeddings.keys())
        cached_vecs = np.array([self._embeddings[k] for k in cached_keys], dtype=np.float32)

        # Since vectors are L2-normalized, dot product = cosine similarity
        similarities = np.dot(cached_vecs, query_vec)
        max_idx = int(np.argmax(similarities))
        max_sim = float(similarities[max_idx])

        if max_sim >= self.similarity_threshold:
            hit_key = cached_keys[max_idx]
            if lang and self._langs.get(hit_key) and self._langs.get(hit_key) != lang:
                # Cross-language near-duplicate: do NOT serve the other-language answer.
                self.misses += 1
                return None
            # Move to end (most recently used)
            self._cache.move_to_end(hit_key)
            self._embeddings.move_to_end(hit_key)
            self._langs.move_to_end(hit_key)
            self.hits += 1
            cached = dict(self._cache[hit_key])
            cached["_cache_hit"] = True
            cached["_cache_similarity"] = round(max_sim, 4)
            return cached

        self.misses += 1
        return None

    def store(self, query_vec: np.ndarray, query_text: str, response_data: Dict[str, Any], lang: str = ""):
        """Store a query-response pair in the cache."""
        key = self._make_key(query_text)
        if not key:
            return

        if query_vec.ndim > 1:
            query_vec = query_vec[0]

        # Evict oldest if at capacity
        while len(self._cache) >= self.max_size:
            self._cache.popitem(last=False)
            self._embeddings.popitem(last=False)
            self._langs.popitem(last=False)

        self._cache[key] = response_data
        self._embeddings[key] = query_vec.copy()
        self._langs[key] = lang

    def get_stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {
            "cache_size": len(self._cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(self.hits / total, 4) if total > 0 else 0.0,
        }

    def clear(self):
        self._cache.clear()
        self._embeddings.clear()
        self.hits = 0
        self.misses = 0


_SEMANTIC_CACHE = None

def get_semantic_cache() -> SemanticCache:
    global _SEMANTIC_CACHE
    if _SEMANTIC_CACHE is None:
        _SEMANTIC_CACHE = SemanticCache()
    return _SEMANTIC_CACHE
