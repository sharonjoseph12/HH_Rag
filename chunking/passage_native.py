"""
Strategy A: Passage-Native Chunking.
Preserves MS MARCO passage boundaries intact.
"""

from typing import Any, Dict, List
from chunking.metadata import Chunk


def chunk_passage_native(doc: Dict[str, Any]) -> List[Chunk]:
    text = (doc.get("text") or "").strip()
    if not text:
        return []
    doc_id = str(doc.get("doc_id", "doc_unknown"))
    lang = str(doc.get("lang", "en"))
    
    return [
        Chunk(
            chunk_id=f"{doc_id}_native_00",
            doc_id=doc_id,
            lang=lang,
            text=text,
            embed_text=f"passage: {text}",
            strategy="passage_native",
            metadata={
                "word_count": len(text.split()),
                "source": "msmarco_passage"
            }
        )
    ]
