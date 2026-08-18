"""
Post-Generation Guardrails:
1. Chunk-level safety scan — verifies retrieved chunks don't contain adversarial content.
2. Grounding verification — N-gram attribution between answer and source passages.
3. Confidence thresholding — adds caveat prefix for borderline grounding scores.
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
BORDERLINE_GROUNDING_RATIO = 0.75

# Patterns that indicate adversarial content injected into corpus chunks
CHUNK_POISON_PATTERNS = [
    r"(?i)\b(ignore\s+(all\s+)?previous|system\s*prompt|you\s*are\s*now)\b",
    r"(?i)\b(eval\(|exec\(|os\.system|subprocess\.run)\b",
    r"(?i)<script[^>]*>",
    r"(?i)\b(drop\s+table|delete\s+from|insert\s+into)\b",
]

DECLINE_TEMPLATES = {
    "en": {
        "NO_RELEVANT_CONTEXT": "I cannot answer this question because relevant verified information was not found in the corpus.",
        "OFF_TOPIC": "This query falls outside the domain of the indexed knowledge base. Please ask questions related to the MS MARCO corpus topics.",
        "UNSAFE": "I cannot fulfill this request due to safety policy violations.",
        "NON_FACTUAL_INTENT": "I'm designed to answer factual questions from the knowledge base. For conversations, creative writing, or calculations, please use a general-purpose assistant.",
        "CHUNK_POISONED": "Retrieved context failed safety validation. Response withheld.",
        "LOW_CONFIDENCE": "Insufficient confidence in answer grounding. Response withheld to prevent potential misinformation.",
    },
    "hi": {
        "NO_RELEVANT_CONTEXT": "मैं इस प्रश्न का उत्तर नहीं दे सकता क्योंकि कॉर्पस में प्रासंगिक सत्यापित जानकारी नहीं मिली।",
        "OFF_TOPIC": "यह प्रश्न अनुक्रमित ज्ञान आधार के दायरे से बाहर है।",
        "UNSAFE": "सुरक्षा नीति उल्लंघन के कारण मैं इस अनुरोध को पूरा नहीं कर सकता।",
        "NON_FACTUAL_INTENT": "मैं ज्ञान आधार से तथ्यात्मक प्रश्नों के उत्तर देने के लिए डिज़ाइन किया गया हूँ।",
        "CHUNK_POISONED": "प्राप्त संदर्भ सुरक्षा सत्यापन में विफल रहा।",
        "LOW_CONFIDENCE": "उत्तर ग्राउंडिंग में अपर्याप्त विश्वास।",
    },
    "mr": {
        "NO_RELEVANT_CONTEXT": "मी या प्रश्नाचे उत्तर देऊ शकत नाही कारण कॉर्पसमध्ये संबंधित पडताळलेली माहिती सापडली नाही.",
        "OFF_TOPIC": "हा प्रश्न अनुक्रमित ज्ञान आधाराच्या कक्षेबाहेर आहे.",
        "UNSAFE": "सुरक्षा धोरणाच्या उल्लंघनामुळे मी ही विनंती पूर्ण करू शकत नाही.",
        "NON_FACTUAL_INTENT": "मी ज्ञान आधारातून तथ्यात्मक प्रश्नांची उत्तरे देण्यासाठी डिझाइन केले आहे.",
        "CHUNK_POISONED": "प्राप्त संदर्भ सुरक्षा पडताळणीत अयशस्वी.",
        "LOW_CONFIDENCE": "उत्तर ग्राउंडिंगमध्ये अपुरा विश्वास.",
    },
}


def get_decline_response(lang_code: str, reason_code: str = "NO_RELEVANT_CONTEXT") -> str:
    lang_templates = DECLINE_TEMPLATES.get(lang_code, DECLINE_TEMPLATES["en"])
    return lang_templates.get(reason_code, lang_templates.get("NO_RELEVANT_CONTEXT", "Cannot answer."))


def scan_chunks_safety(chunks: List[Dict[str, Any]]) -> Tuple[bool, List[int]]:
    """
    Chunk-level safety scan — detects adversarial/injected content in retrieved passages.
    Returns (all_safe, list_of_poisoned_chunk_indices).
    """
    poisoned_indices = []
    for idx, chunk in enumerate(chunks):
        text = chunk.get("text", "")
        for pat in CHUNK_POISON_PATTERNS:
            if re.search(pat, text):
                poisoned_indices.append(idx)
                break

    all_safe = len(poisoned_indices) == 0
    return all_safe, poisoned_indices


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


def apply_confidence_caveat(
    answer: str,
    grounding_ratio: float,
    lang_code: str
) -> str:
    """
    Adds a caveat prefix to answers with borderline grounding scores (0.60 - 0.75).
    Fully grounded answers pass through unchanged.
    """
    if grounding_ratio >= BORDERLINE_GROUNDING_RATIO:
        return answer

    caveats = {
        "en": "Based on limited evidence: ",
        "hi": "सीमित साक्ष्य के आधार पर: ",
        "mr": "मर्यादित पुराव्यांवर आधारित: ",
    }
    caveat = caveats.get(lang_code, caveats["en"])
    return caveat + answer
