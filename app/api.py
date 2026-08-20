"""
FastAPI Server — Voice-Enabled Multilingual Indic RAG with LLM & TTS.
Endpoints:
- POST /query: Full RAG pipeline (Text / Audio → Answer + Voice)
- GET /health: Status & system capabilities
- GET /cache-stats: Semantic cache statistics
- GET /: Command Center UI
"""

import sys
import time
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.orchestrator import get_orchestrator
from pipeline.schemas import QueryRequest, QueryResponse
from pipeline.cache import get_semantic_cache

app = FastAPI(
    title="VAANI — Voice Indic RAG Studio | HH Goa 2026",
    description="Sub-50ms Hybrid Multilingual RAG with Groq LLM Synthesis, Cross-Encoder Reranking, Sarvam TTS Voice Output, and 4-Tier Cascaded Guardrails",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    orchestrator = get_orchestrator()
    _ = orchestrator.embedder.encode_queries("warmup query for model initialization")


@app.get("/health")
def health_check():
    indexes_ready = all(
        (config.INDEX_DIR / f"passage_native_{lang}.faiss").exists()
        for lang in config.LANGUAGES
    )
    return {
        "status": "healthy" if indexes_ready else "degraded",
        "active_languages": config.LANGUAGES,
        "indexes_loaded": indexes_ready,
        "embedding_model": config.EMBEDDING_MODEL_NAME,
        "reranker_model": config.CROSS_ENCODER_MODEL if config.RERANKER_ENABLED else "disabled",
        "generation_mode": config.GENERATION_MODE,
        "llm_model": config.GROQ_MODEL if config.LLM_ENABLED else "disabled",
        "tts_enabled": config.TTS_ENABLED,
        "tts_model": config.SARVAM_TTS_MODEL if config.TTS_ENABLED else "disabled",
        "max_retrieval_budget_ms": config.MAX_RETRIEVAL_LATENCY_MS,
        "max_pipeline_budget_ms": config.MAX_PIPELINE_LATENCY_MS,
    }


@app.get("/livez")
def liveness():
    """K8s liveness probe: process is up."""
    return {"status": "alive"}


@app.get("/readyz")
def readiness():
    """K8s readiness probe: verifies every index is resident and the pipeline is warm."""
    orch = get_orchestrator()
    indexes = orch.index_manager.verify_preloaded()
    all_loaded = all(s is not None for s in indexes.values())
    if not all_loaded:
        missing = [lang for lang, s in indexes.items() if s is None]
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "missing_indexes": missing},
        )
    return {
        "status": "ready",
        "indexes_loaded": all_loaded,
        "languages": list(indexes.keys()),
        "circuit_breakers": orch.harness.circuit_telemetry(),
    }


@app.get("/metrics")
def metrics():
    """Prometheus-format metrics (histograms, counters, gauges)."""
    from fastapi.responses import PlainTextResponse
    from pipeline.metrics import get_metrics
    return PlainTextResponse(get_metrics().render())


@app.get("/cache-stats")
def cache_stats():
    cache = get_semantic_cache()
    return cache.get_stats()


@app.post("/query", response_model=QueryResponse)
async def process_query(
    text: Optional[str] = Form(None),
    language_hint: Optional[str] = Form("hi"),
    audio: Optional[UploadFile] = File(None),
    enable_tts: Optional[str] = Form("true"),
    generation_mode: Optional[str] = Form(None),
):
    orchestrator = get_orchestrator()
    audio_bytes = None
    if audio:
        audio_bytes = await audio.read()

    req = QueryRequest(
        text=text,
        audio_bytes=audio_bytes,
        language_hint=language_hint,
        enable_tts=enable_tts.lower() in ("true", "1", "yes") if enable_tts else True,
        generation_mode=generation_mode,
    )

    response = await orchestrator.execute(req)
    return response


@app.post("/tts")
async def tts_synthesis(payload: dict):
    """Async voice for the UI's voice-after-answer pipeline.

    Synthesizes Sarvam TTS for arbitrary text so the browser can render the text
    answer instantly and stream in the voice afterwards (10+s TTS no longer blocks
    the answer).
    """
    text = (payload.get("text") or "").strip()
    lang = payload.get("language_hint") or "hi"
    if not text:
        raise HTTPException(400, "text is required")
    orchestrator = get_orchestrator()
    audio = await orchestrator.synthesize_speech(text, lang)
    if not audio:
        raise HTTPException(503, "TTS synthesis unavailable")
    return {"audio_base64": audio, "language": lang}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">🌴</text></svg>'
    from fastapi.responses import Response
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/", response_class=HTMLResponse)
def root_ui():
    from app.ui import get_command_center_html
    return get_command_center_html()
