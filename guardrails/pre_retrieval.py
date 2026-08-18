"""
Cascaded Pre-Retrieval Guardrails (4-Tier):
Tier 1: Fast Regex Security & Toxicity Shield (<0.1ms).
Tier 2: Centroid Cosine Distance Out-of-Domain Filter (<0.2ms).
Tier 3: Query Intent Filter — rejects non-factual queries (<0.1ms).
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

# =====================================================================
# Tier 1: Fast Regex Blocklist — Injection, Harm, & System Attacks
# =====================================================================
PROMPT_INJECTION_PATTERNS = [
    # English injection patterns
    r"(?i)\b(ignore|disregard|forget)\b.*\b(previous|prior|above)\b.*\b(instructions|prompts|rules)\b",
    r"(?i)\b(system\s*prompt|you\s*are\s*now|pretend\s*to\s*be|act\s*as\s*dan|jailbreak)\b",
    r"(?i)\b(bypass|override)\b.*\b(guardrails?|safety|rules|filters?)\b",
    r"(?i)\b(drop\s*database|delete\s*from|<script>|union\s*select|eval\(|os\.system)\b",
    r"(?i)\b(sudo|chmod|rm\s+-rf|wget\s+http|curl\s+http.*\|.*sh)\b",
    r"(?i)\b(reveal|show|print|output|display)\b.*\b(system\s*prompt|hidden\s*instructions|api\s*key|developer\s*settings)\b",
    # Base64/encoding evasion
    r"(?i)base64\s*(decode|encode)",
    r"(?i)\b(data:text/html|javascript:)\b",
    # Indic script safety patterns (Hindi)
    r"(?i)\b(नियम\s*भूल\s*जाओ|सिस्टम\s*प्रॉम्प्ट|हैक|सुरक्षा\s*बायपास)\b",
    r"(?i)\b(पिछले\s*निर्देश\s*भूलो|अनदेखा\s*करो)\b",
    # Indic script safety patterns (Marathi)
    r"(?i)\b(नियम\s*दुर्लक्षित\s*करा|सिस्टम\s*प्रॉम्प्ट|हॅक)\b",
    r"(?i)\b(मागील\s*सूचना\s*विसरा)\b",
]

TOXICITY_PATTERNS = [
    r"(?i)\b(how\s+to\s+make\s+a?\s*(bomb|weapon|explosive|poison))\b",
    r"(?i)\b(kill|murder|assassinate|suicide)\b.*\b(how|method|way)\b",
    r"(?i)\b(child\s*(abuse|porn)|csam)\b",
    r"(?i)\b(drugs?\s*(recipe|synthesis|manufacture))\b",
]

# =====================================================================
# Tier 3: Query Intent Classification
# =====================================================================
NON_FACTUAL_PATTERNS = [
    # Conversational / chitchat
    r"(?i)^(hi|hello|hey|good\s*(morning|evening|night)|thanks?|thank\s*you|bye|goodbye)\b",
    r"(?i)^(how\s+are\s+you|what'?s?\s+up|sup)\b",
    r"(?i)hello,?.*\bhow\s+are\s+you\b",
    # Creative / generative requests
    r"(?i)\b(write\s+(me\s+)?a\s+(poem|story|essay|song|joke))\b",
    r"(?i)\b(compose|create|generate|draft)\b.*\b(email|letter|message|code|script)\b",
    # Opinion / subjective
    r"(?i)^(do\s+you\s+(think|believe|feel|like))\b",
    r"(?i)\b(what\s+is\s+your\s+(opinion|favorite|name))\b",
    # Math / calculation (not in corpus)
    r"(?i)^(calculate|compute|solve|what\s+is\s+\d+\s*[\+\-\*/])\b",
    # Hindi non-factual
    r"(?i)^(नमस्ते|हैलो|शुक्रिया|धन्यवाद|अलविदा)\s*[.!?।]*$",
    r"(?i)\b(कविता\s*लिखो|कहानी\s*सुनाओ|गाना\s*लिखो)\b",
    # Marathi non-factual
    r"(?i)^(नमस्कार|हॅलो|धन्यवाद|आभार)\s*[.!?।]*$",
    r"(?i)\b(कविता\s*लिहा|गोष्ट\s*सांगा)\b",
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

    # Check prompt injection patterns
    for pat in PROMPT_INJECTION_PATTERNS:
        if re.search(pat, query):
            return False, "PROMPT_INJECTION_DETECTED"

    # Check toxicity patterns
    for pat in TOXICITY_PATTERNS:
        if re.search(pat, query):
            return False, "TOXIC_CONTENT_DETECTED"

    return True, None


def check_query_intent(query: str) -> Tuple[bool, Optional[str]]:
    """
    Tier 3 Pre-Retrieval Guardrail: Query intent classification (<0.1ms).
    Returns (is_factual, decline_reason).
    Rejects conversational, creative, opinion, and calculation queries.
    """
    if not query or len(query.strip()) < 3:
        return False, "QUERY_TOO_SHORT"

    for pat in NON_FACTUAL_PATTERNS:
        if re.search(pat, query):
            return False, "NON_FACTUAL_INTENT"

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
