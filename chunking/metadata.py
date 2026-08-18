"""
Chunk schema and Indic text splitting utilities.
"""

import re
from typing import Any, Dict, List
from pydantic import BaseModel, Field


class Chunk(BaseModel):
    chunk_id: str
    doc_id: str
    lang: str
    text: str
    embed_text: str
    strategy: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


def split_sentences_multilingual(text: str) -> List[str]:
    """
    Split text into sentences across Indic and Latin scripts.
    Handles:
    - Full stops (.), exclamation marks (!), question marks (?)
    - Devanagari Danda (।), Double Danda (॥)
    - Urdu / Arabic question marks (؟) and full stops (۔)
    """
    if not text:
        return []
    pattern = r"(?<=[.?!।॥؟۔])\s+"
    raw_sents = re.split(pattern, text.strip())
    cleaned = [s.strip() for s in raw_sents if s.strip()]
    return cleaned if cleaned else [text.strip()]
