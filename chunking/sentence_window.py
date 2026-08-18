"""
Strategy B: Sentence-Window (+/- 1) Chunking.
Embeds the focal center sentence while expanding retrieval window with adjacent context.
"""

from typing import Any, Dict, List
from chunking.metadata import Chunk, split_sentences_multilingual


def chunk_sentence_window(doc: Dict[str, Any], window_size: int = 1) -> List[Chunk]:
    text = (doc.get("text") or "").strip()
    if not text:
        return []
    doc_id = str(doc.get("doc_id", "doc_unknown"))
    lang = str(doc.get("lang", "en"))
    
    sentences = split_sentences_multilingual(text)
    if not sentences:
        return []
        
    chunks: List[Chunk] = []
    n = len(sentences)
    
    for i, center_sent in enumerate(sentences):
        start_idx = max(0, i - window_size)
        end_idx = min(n, i + window_size + 1)
        expanded_context = " ".join(sentences[start_idx:end_idx])
        
        chunks.append(
            Chunk(
                chunk_id=f"{doc_id}_sw_{i:03d}",
                doc_id=doc_id,
                lang=lang,
                text=expanded_context,
                embed_text=f"passage: {center_sent}",
                strategy="sentence_window",
                metadata={
                    "center_sentence": center_sent,
                    "sentence_idx": i,
                    "total_sentences": n
                }
            )
        )
    return chunks
