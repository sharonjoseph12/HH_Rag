"""
Post-Generation Guardrail:
Validates that generated answer is strictly grounded in retrieved passages.
"""

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

MIN_GROUNDING_OVERLAP_RATIO = 0.60

DECLINE_TEMPLATES = {
    "en": "I cannot answer this question because relevant verified information was not found in the corpus.",
    "hi": "मैं इस प्रश्न का उत्तर नहीं दे सकता क्योंकि कॉर्पस में प्रासंगिक सत्यापित जानकारी नहीं मिली।",
    "mr": "मी या प्रश्नाचे उत्तर देऊ शकत नाही कारण कॉर्पसमध्ये संबंधित पडताळलेली माहिती सापडली नाही.",
}


def get_decline_response(lang_code: str, reason_code: str = "NO_RELEVANT_CONTEXT") -> str:
    return DECLINE_TEMPLATES.get(lang_code, DECLINE_TEMPLATES["en"])


def verify_grounding(
    generated_text: str,
    retrieved_chunks: List[Dict[str, Any]],
    min_ratio: float = MIN_GROUNDING_OVERLAP_RATIO
) -> Tuple[bool, float]:
    """
    Computes lexical N-gram attribution between generated answer and retrieved source text.
    Returns (is_grounded, overlap_ratio).
    """
    if not generated_text or not generated_text.strip():
        return False, 0.0
        
    if not retrieved_chunks:
        return False, 0.0
        
    ans_words = set(re.findall(r"\w+", generated_text.lower(), re.UNICODE))
    if not ans_words:
        return True, 1.0
        
    source_words = set()
    for chunk in retrieved_chunks:
        source_words.update(re.findall(r"\w+", chunk.get("text", "").lower(), re.UNICODE))
        
    overlap_count = len(ans_words.intersection(source_words))
    ratio = overlap_count / len(ans_words)
    
    is_grounded = ratio >= min_ratio
    return is_grounded, float(ratio)
