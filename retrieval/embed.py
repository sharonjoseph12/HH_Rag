"""
Dense Vector Embedder using intfloat/multilingual-e5-small.
Strictly requires 'passage: ' and 'query: ' prefixes.
Supports CUDA, MPS, and CPU.
"""

import sys
from pathlib import Path
from typing import List, Union
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config


class MultilingualEmbedder:
    def __init__(self, model_name: str = config.EMBEDDING_MODEL_NAME, device: str = None):
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
            
        print(f"Loading embedding model '{model_name}' on device '{self.device}'...")
        self.model = SentenceTransformer(model_name, device=self.device)
        # FP16 halves GPU memory + ~2x throughput (critical on the 4GB 3050 Laptop GPU).
        if self.device == "cuda" and config.EMBED_FP16 and torch.cuda.is_available():
            self.model.half()
            print(f"[embed] FP16 enabled on {self.device}")
        self._prewarm()

    def _prewarm(self):
        """Warm CUDA kernels + trigger lazy allocator setup so the first real query
        doesn't pay cold-start latency."""
        try:
            self.encode_queries("warmup")
        except Exception as exc:
            print(f"[embed] prewarm skipped ({exc!r})")

    def encode_passages(self, passages: List[str], batch_size: int = 256, show_progress: bool = True) -> np.ndarray:
        """Encode corpus passages with 'passage: ' prefix and L2 normalization."""
        prefixed = [f"passage: {p.strip()}" for p in passages]
        embeddings = self.model.encode(
            prefixed,
            batch_size=batch_size,
            show_progress_bar=show_progress,
            normalize_embeddings=True,
            convert_to_numpy=True
        )
        return embeddings.astype(np.float32)

    def encode_queries(self, queries: Union[str, List[str]], show_progress: bool = False) -> np.ndarray:
        """Encode search queries with 'query: ' prefix and L2 normalization.

        Uses a fast path that runs SentenceTransformer's own tokenize/forward/pool
        pipeline directly (bypassing the ~20ms per-call Python overhead of encode()),
        producing embeddings identical to encode() (validated cos == 1.0), so the
        existing FAISS index remains valid.
        """
        if isinstance(queries, str):
            queries = [queries]
        prefixed = [f"query: {q.strip()}" for q in queries]
        try:
            feats = self.model.preprocess(prefixed)
            for key, val in feats.items():
                if isinstance(val, torch.Tensor):
                    feats[key] = val.to(self.device)
            out = self.model(feats)
            emb = out["sentence_embedding"].detach().to(torch.float32).cpu().numpy()
            emb = emb / np.linalg.norm(emb, axis=1, keepdims=True)
            return emb.astype(np.float32)
        except Exception as exc:
            print(f"[embed] fast path failed ({exc!r}); falling back to encode()")
            embeddings = self.model.encode(
                prefixed,
                batch_size=len(queries),
                show_progress_bar=show_progress,
                normalize_embeddings=True,
                convert_to_numpy=True
            )
            return embeddings.astype(np.float32)


_EMBEDDER_INSTANCE = None

def get_embedder() -> MultilingualEmbedder:
    global _EMBEDDER_INSTANCE
    if _EMBEDDER_INSTANCE is None:
        _EMBEDDER_INSTANCE = MultilingualEmbedder()
    return _EMBEDDER_INSTANCE
