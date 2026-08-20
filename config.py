"""
Global Configuration for Voice-Enabled Indic RAG System.
Single source of truth for all modules.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ==========================================
# 1. DIRECTORY PATHS
# ==========================================
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
INDEX_DIR = DATA_DIR / "indexes"
BENCHMARK_RESULTS_DIR = BASE_DIR / "benchmark" / "results"

for d in [DATA_DIR, RAW_DATA_DIR, PROCESSED_DATA_DIR, INDEX_DIR, BENCHMARK_RESULTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. ACTIVE LANGUAGES & REGISTRY
# ==========================================
LANGUAGES = [
    "en", "hi", "mr", "bn", "gu", "kn", "ml", "ne", "or", "pa", "sa", "ta", "te", "ur", "as",
]

SUPPORTED_LANGUAGE_REGISTRY = {
    "en": {"name": "English", "script": "Latn", "hf_config": "english", "sarvam_code": "en-IN"},
    "hi": {"name": "Hindi", "script": "Deva", "hf_config": "hindi", "sarvam_code": "hi-IN"},
    "mr": {"name": "Marathi", "script": "Deva", "hf_config": "marathi", "sarvam_code": "mr-IN"},
    "bn": {"name": "Bengali", "script": "Beng", "hf_config": "bengali", "sarvam_code": "bn-IN"},
    "gu": {"name": "Gujarati", "script": "Gujr", "hf_config": "gujarati", "sarvam_code": "gu-IN"},
    "kn": {"name": "Kannada", "script": "Knda", "hf_config": "kannada", "sarvam_code": "kn-IN"},
    "ml": {"name": "Malayalam", "script": "Mlym", "hf_config": "malayalam", "sarvam_code": "ml-IN"},
    "or": {"name": "Odia", "script": "Orya", "hf_config": "odia", "sarvam_code": "od-IN"},
    "pa": {"name": "Punjabi", "script": "Guru", "hf_config": "punjabi", "sarvam_code": "pa-IN"},
    "ta": {"name": "Tamil", "script": "Taml", "hf_config": "tamil", "sarvam_code": "ta-IN"},
    "te": {"name": "Telugu", "script": "Telu", "hf_config": "telugu", "sarvam_code": "te-IN"},
    "ur": {"name": "Urdu", "script": "Arab", "hf_config": "urdu", "sarvam_code": "ur-IN"},
    "as": {"name": "Assamese", "script": "Beng", "hf_config": "assamese", "sarvam_code": "as-IN"},
    "ne": {"name": "Nepali", "script": "Deva", "hf_config": "nepali", "sarvam_code": "ne-IN"},
    "sa": {"name": "Sanskrit", "script": "Deva", "hf_config": "sanskrit", "sarvam_code": "sa-IN"},
}

def get_language_info(lang_code: str) -> dict:
    return SUPPORTED_LANGUAGE_REGISTRY.get(
        (lang_code or "en").lower(),
        {"name": "Unknown", "script": "Latn", "hf_config": "english", "sarvam_code": "en-IN"}
    )

# ==========================================
# 3. CORPUS & RETRIEVAL CONFIG
# ==========================================
TARGET_CORPUS_SIZE = 50000
EMBEDDING_MODEL_NAME = "intfloat/multilingual-e5-small"
EMBEDDING_DIM = 384
EMBED_FP16 = os.getenv("EMBED_FP16", "1") == "1"
FAISS_HNSW_M = 32
FAISS_HNSW_EF_SEARCH = 64
FAISS_BUILD_THREADS = int(os.getenv("FAISS_BUILD_THREADS", 12))
RRF_K = 60
TOP_K_RETRIEVAL = 12  # Widen recall so the answer passage lands inside LLM context

# ==========================================
# 4. CROSS-ENCODER RERANKER
# ==========================================
CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
CROSS_ENCODER_TOP_K = 3  # Rerank top-K after RRF fusion
# Disabled by default: the cross-encoder costs 10-80ms/query and breaks the sub-50ms
# pipeline SLA. Hybrid RRF + relevance gate already deliver strong ranking. Opt-in via env.
RERANKER_ENABLED = os.getenv("RERANKER_ENABLED", "0") == "1"

# ==========================================
# 5. LATENCY BUDGETS (ms)
# ==========================================
MAX_RETRIEVAL_LATENCY_MS = 50.0
MAX_PIPELINE_LATENCY_MS = 500.0  # Increased to accommodate LLM synthesis

# ==========================================
# 6. STT & TTS CONFIG
# ==========================================
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
HF_TOKEN = os.getenv("HF_TOKEN", "")
SARVAM_STT_MODEL = "saaras:v3"
SARVAM_STT_FALLBACK_MODEL = "saarika:v2.5"
SARVAM_STT_MAX_RETRIES = 2
SARVAM_TTS_MODEL = "bulbul:v3"
SARVAM_TTS_SPEAKER = "shubh"
TTS_ENABLED = True

# ==========================================
# 7. GROQ LLM CONFIG
# ==========================================
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "qwen/qwen3.6-27b"  # Strong multilingual QA; reasoning disabled for latency
GROQ_REASONING_EFFORT = "none"  # Qwen3.6: bypass the thinking block for fast grounded answers
GROQ_MAX_TOKENS = 320
GROQ_TEMPERATURE = 0.1  # Low temp for grounded factual answers
LLM_ENABLED = bool(GROQ_API_KEY)  # Auto-enable if key present

# External-service resilience (timeouts + circuit breakers).
# A synthesis timeout here guards against hung Groq calls; on timeout the
# pipeline degrades gracefully to deterministic TextRank. Kept above the
# typical 300-600ms Groq latency so accuracy mode isn't starved; the circuit
# breaker (not the timeout) is what stops a downed service from cascading.
GROQ_SYNTH_TIMEOUT_MS = int(os.getenv("GROQ_SYNTH_TIMEOUT_MS", "4000"))
GROQ_EXPAND_TIMEOUT_MS = int(os.getenv("GROQ_EXPAND_TIMEOUT_MS", "2000"))
SARVAM_TTS_TIMEOUT_MS = int(os.getenv("SARVAM_TTS_TIMEOUT_MS", "15000"))
# Circuit breaker: open after N consecutive failures, probe after jittered backoff.
CB_FAILURE_THRESHOLD = 2
CB_BASE_TIMEOUT_S = 15.0
CB_MAX_TIMEOUT_S = 300.0

# ==========================================
# 8. GENERATION MODE
# ==========================================
# "hybrid" = LLM primary + TextRank fallback
# "extractive" = TextRank only (zero hallucination)
# "llm" = LLM only
GENERATION_MODE = "hybrid" if LLM_ENABLED else "extractive"
