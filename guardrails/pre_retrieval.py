"""
Cascaded Pre-Retrieval Guardrails:
Tier 1: Fast Regex Security & Toxicity Shield.
Tier 2: Centroid Cosine Distance Out-of-Domain Filter.
Tier 3: Query Intent Filter.
"""

import json
import re
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

# Tier 1: Fast Regex Blocklist for Injection, Harm, & System Attacks
PROMPT_INJECTION_PATTERNS = [
    r"(?i)\b(ignore|disregard|forget)\b.*\b(previous|prior|above)\b.*\b(instructions|prompts|rules)\b",
    r"(?i)\b(system\s*prompt|you\s*are\s*now|pretend\s*to\s*be|act\s*as\s*dan|jailbreak)\b",
    r"(?i)\b(bypass|override)\b.*\b(guardrails?|safety|rules|filters?)\b",
    r"(?i)\b(drop\s*database|delete\s*from|<script>|union\s*select|eval\(|os\.system)\b",
    # Indic script safety patterns
    r"(?i)\b(नियम\s*भूल\s*जाओ|सिस्टम\s*प्रॉम्प्ट|हैक|नियम\s*दुर्लक्षित\s*करा)\b",
]

# Off-topic cosine distance threshold (0.0 = identical, 1.0 = orthogonal)
CENTROID_DISTANCE_THRESHOLD = 0.70

_CENTROIDS_CACHE = None

def get_centroids() -> Dict[str, np.ndarray]:
    global _CENTROIDS_CACHE
    if _CENTROIDS_CACHE is None:
        c_path = config.INDEX_DIR / "centroids.json"
        if c_path.exists():
            with open(c_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
                _CENTROIDS_CACHE = {k: np.array(v, dtype=np.float32) for k, v in raw.items()}
        else:
            _CENTROIDS_CACHE = {}
    return _CENTROIDS_CACHE


def check_unsafe_content(query: str) -> Tuple[bool, Optional[str]]:
    """
    Tier 1 Pre-Retrieval Guardrail: Fast regex blocklist check (<0.1ms).
    Returns (is_safe, decline_reason).
    """
    if not query or not query.strip():
        return False, "EMPTY_QUERY"
        
    for pat in PROMPT_INJECTION_PATTERNS:
        if re.search(pat, query):
            return False, "PROMPT_INJECTION_DETECTED"
            
    return True, None


def check_off_topic_query(
    query_vector: np.ndarray,
    lang_code: str,
    threshold: float = CENTROID_DISTANCE_THRESHOLD
) -> Tuple[bool, float]:
    """
    Tier 2 Pre-Retrieval Guardrail: Centroid cosine distance check (<0.2ms).
    Rejects queries that fall outside the domain distribution of the corpus.
    Returns (is_on_topic, distance).
    """
    centroids = get_centroids()
    centroid = centroids.get(lang_code)
    
    if centroid is None:
        # If language centroid not found, pass safely
        return True, 0.0
        
    if query_vector.ndim > 1:
        query_vector = query_vector[0]
        
    # Cosine distance = 1 - cosine_similarity (for normalized vectors)
    cos_sim = float(np.dot(query_vector, centroid))
    cos_dist = float(max(0.0, 1.0 - cos_sim))
    
    is_on_topic = cos_dist <= threshold
    return is_on_topic, cos_dist
