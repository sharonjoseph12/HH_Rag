"""
FastAPI Server for Voice-Enabled Multilingual Indic RAG.
Endpoints:
- POST /query: Full RAG pipeline (JSON / Audio / Text)
- GET /health: Status & Index health
- GET /benchmark: Latency profile & SLA validation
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

app = FastAPI(
    title="HH Goa 2026 — Voice Indic RAG Command Center",
    description="Sub-50ms Hybrid Multilingual RAG with Zero-Hallucination Deterministic Synthesis",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        "model": config.EMBEDDING_MODEL_NAME,
        "max_retrieval_budget_ms": config.MAX_RETRIEVAL_LATENCY_MS,
        "max_pipeline_budget_ms": config.MAX_PIPELINE_LATENCY_MS,
    }


@app.post("/query", response_model=QueryResponse)
async def process_query(
    text: Optional[str] = Form(None),
    language_hint: Optional[str] = Form("hi"),
    audio: Optional[UploadFile] = File(None)
):
    orchestrator = get_orchestrator()
    audio_bytes = None
    if audio:
        audio_bytes = await audio.read()

    req = QueryRequest(
        text=text,
        audio_bytes=audio_bytes,
        language_hint=language_hint
    )
    
    response = await orchestrator.execute(req)
    return response


@app.get("/", response_class=HTMLResponse)
def root_ui():
    from app.ui import get_command_center_html
    return get_command_center_html()
