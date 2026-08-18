"""
Strategy C: Semantic Boundary Chunking.
Splits multi-sentence text at cosine distance inflection points between adjacent sentences.
"""

from typing import Any, Dict, List, Optional
import numpy as np
from chunking.metadata import Chunk, split_sentences_multilingual


def chunk_semantic(
    doc: Dict[str, Any],
    embedder: Optional[Any] = None,
    distance_threshold: float = 0.40
) -> List[Chunk]:
    text = (doc.get("text") or "").strip()
    if not text:
        return []
    doc_id = str(doc.get("doc_id", "doc_unknown"))
    lang = str(doc.get("lang", "en"))
    
    sentences = split_sentences_multilingual(text)
    if len(sentences) <= 2 or embedder is None:
        return [
            Chunk(
                chunk_id=f"{doc_id}_sem_00",
                doc_id=doc_id,
                lang=lang,
                text=text,
                embed_text=f"passage: {text}",
                strategy="semantic",
                metadata={"split_count": 1}
            )
        ]
    
    try:
        # Batch encode sentences
        prefixed = [f"passage: {s}" for s in sentences]
        embeddings = embedder.encode(prefixed, normalize_embeddings=True)
        
        chunks: List[Chunk] = []
        current_group = [sentences[0]]
        
        for i in range(len(sentences) - 1):
            cos_sim = float(np.dot(embeddings[i], embeddings[i + 1]))
            dist = 1.0 - cos_sim
            
            if dist > distance_threshold:
                chunk_text = " ".join(current_group)
                chunks.append(
                    Chunk(
                        chunk_id=f"{doc_id}_sem_{len(chunks):02d}",
                        doc_id=doc_id,
                        lang=lang,
                        text=chunk_text,
                        embed_text=f"passage: {chunk_text}",
                        strategy="semantic",
                        metadata={"split_distance": round(dist, 4)}
                    )
                )
                current_group = [sentences[i + 1]]
            else:
                current_group.append(sentences[i + 1])
                
        if current_group:
            chunk_text = " ".join(current_group)
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}_sem_{len(chunks):02d}",
                    doc_id=doc_id,
                    lang=lang,
                    text=chunk_text,
                    embed_text=f"passage: {chunk_text}",
                    strategy="semantic",
                    metadata={"split_distance": 0.0}
                )
            )
        return chunks
    except Exception:
        # Fallback to single chunk if embedder fails
        return [
            Chunk(
                chunk_id=f"{doc_id}_sem_00",
                doc_id=doc_id,
                lang=lang,
                text=text,
                embed_text=f"passage: {text}",
                strategy="semantic",
                metadata={"fallback": True}
            )
        ]
