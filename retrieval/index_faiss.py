"""
FAISS HNSW Index Manager.
Builds and searches IndexHNSWFlat with sub-1ms graph traversal on CPU.
"""

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple
import faiss
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config


def _enable_faiss_threads() -> None:
    """HNSW graph construction is CPU-bound; parallelize across cores (default = 1)."""
    try:
        faiss.omp_set_num_threads(config.FAISS_BUILD_THREADS)
    except Exception:  # noqa: BLE001
        pass


class FAISSIndexManager:
    def __init__(self, index_dir: Path = config.INDEX_DIR):
        self.index_dir = index_dir
        self.indexes: Dict[str, faiss.Index] = {}
        self.metadata: Dict[str, List[Dict[str, Any]]] = {}
        _enable_faiss_threads()

    def build_hnsw_index(
        self,
        embeddings: np.ndarray,
        records: List[Dict[str, Any]],
        lang_code: str,
        strategy_name: str = "passage_native",
        M: int = config.FAISS_HNSW_M,
        ef_search: int = config.FAISS_HNSW_EF_SEARCH,
        ef_construction: int = 64
    ) -> str:
        """
        Builds an IndexHNSWFlat index with Inner Product metric (cosine similarity on normalized vectors).
        """
        dim = embeddings.shape[1]
        num_vectors = embeddings.shape[0]
        
        print(f"Building FAISS HNSW (M={M}, efConst={ef_construction}) for {lang_code.upper()} ({num_vectors:,} vectors)...")
        
        # IndexHNSWFlat with Inner Product (IP) metric
        index = faiss.IndexHNSWFlat(dim, M, faiss.METRIC_INNER_PRODUCT)
        index.hnsw.efConstruction = ef_construction
        index.hnsw.efSearch = ef_search
        
        # Add vectors
        index.add(embeddings)
        
        # Save index file
        idx_filename = f"{strategy_name}_{lang_code}.faiss"
        meta_filename = f"{strategy_name}_{lang_code}_meta.json"
        
        idx_path = self.index_dir / idx_filename
        meta_path = self.index_dir / meta_filename
        
        faiss.write_index(index, str(idx_path))
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False)
            
        print(f"Saved FAISS index -> {idx_path} ({idx_path.stat().st_size / (1024*1024):.1f} MB)")
        return str(idx_path)

    def load_index(self, lang_code: str, strategy_name: str = "passage_native") -> bool:
        """Loads index and metadata into memory (memory-mapped where supported)."""
        idx_path = self.index_dir / f"{strategy_name}_{lang_code}.faiss"
        meta_path = self.index_dir / f"{strategy_name}_{lang_code}_meta.json"

        key = f"{strategy_name}_{lang_code}"
        if not idx_path.exists() or not meta_path.exists():
            return False

        try:
            index = faiss.read_index(str(idx_path), faiss.IO_FLAG_MMAP)
        except Exception:  # noqa: BLE001
            index = faiss.read_index(str(idx_path))
        index.hnsw.efSearch = config.FAISS_HNSW_EF_SEARCH

        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.indexes[key] = index
        self.metadata[key] = meta
        return True

    def verify_preloaded(self) -> Dict[str, Any]:
        """Confirms every language index + metadata is resident in memory."""
        status = {}
        for lang in config.LANGUAGES:
            key = f"passage_native_{lang}"
            if key in self.indexes and key in self.metadata:
                status[lang] = {
                    "vectors": int(self.indexes[key].ntotal),
                    "metadata": len(self.metadata[key]),
                    "mmap": self.indexes[key].is_mmap if hasattr(self.indexes[key], "is_mmap") else "n/a",
                }
            else:
                status[lang] = None
        return status

    def search(
        self,
        query_vector: np.ndarray,
        lang_code: str,
        top_k: int = config.TOP_K_RETRIEVAL,
        strategy_name: str = "passage_native"
    ) -> List[Dict[str, Any]]:
        """Executes sub-1ms vector search."""
        key = f"{strategy_name}_{lang_code}"
        if key not in self.indexes:
            loaded = self.load_index(lang_code, strategy_name)
            if not loaded:
                return []
                
        index = self.indexes[key]
        meta = self.metadata[key]
        
        if query_vector.ndim == 1:
            query_vector = np.expand_dims(query_vector, axis=0)
            
        distances, indices = index.search(query_vector.astype(np.float32), top_k)
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(meta):
                continue
            item = dict(meta[idx])
            item["score"] = float(dist)
            results.append(item)
            
        return results


_INDEX_MANAGER = None

def get_index_manager() -> FAISSIndexManager:
    global _INDEX_MANAGER
    if _INDEX_MANAGER is None:
        _INDEX_MANAGER = FAISSIndexManager()
    return _INDEX_MANAGER
