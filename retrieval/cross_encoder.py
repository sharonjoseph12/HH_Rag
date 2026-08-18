"""
Cross-Encoder Neural Reranker — Precision reranking after initial retrieval.
Uses ms-marco-MiniLM-L-6-v2 for query-passage relevance scoring.
Runs after RRF fusion to promote the most relevant passages to top positions.
"""

import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config


class CrossEncoderReranker:
    """
    Neural cross-encoder reranker for precision passage reranking.
    Scores each (query, passage) pair jointly for fine-grained relevance.
    """

    def __init__(self, model_name: str = None):
        self.model_name = model_name or config.CROSS_ENCODER_MODEL
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"Loading cross-encoder '{self.model_name}' on '{device}'...")
            self._model = CrossEncoder(self.model_name, device=device)
        return self._model

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = None,
    ) -> List[Dict[str, Any]]:
        """
        Rerank candidate passages by cross-encoder relevance score.
        Returns reranked list with 'rerank_score' field added.
        """
        if not candidates or not query:
            return candidates

        top_k = top_k or config.CROSS_ENCODER_TOP_K
        model = self._load_model()

        # Build (query, passage) pairs
        pairs = [(query, c.get("text", "")) for c in candidates]

        # Score all pairs
        scores = model.predict(pairs)

        # Attach scores and sort
        for i, score in enumerate(scores):
            candidates[i]["rerank_score"] = float(score)

        reranked = sorted(candidates, key=lambda x: x.get("rerank_score", 0), reverse=True)

        # Update ranks
        for i, item in enumerate(reranked):
            item["final_rank"] = i + 1

        return reranked[:top_k]


_RERANKER = None

def get_reranker() -> CrossEncoderReranker:
    global _RERANKER
    if _RERANKER is None:
        _RERANKER = CrossEncoderReranker()
    return _RERANKER
