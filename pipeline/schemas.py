"""
Pydantic v2 Schemas for RAG Pipeline.
Strict type safety at every stage boundary.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class StageTiming(BaseModel):
    stage: str
    ms: float
    success: bool = True
    details: Optional[str] = None


class GuardrailFlags(BaseModel):
    is_safe: bool = True
    is_on_topic: bool = True
    centroid_distance: float = 0.0
    is_grounded: bool = True
    grounding_overlap: float = 1.0
    declined: bool = False
    decline_reason_code: Optional[str] = None
    # Neural Prompt-Guard shield (tiered escalation) telemetry
    neural_guard_label: Optional[str] = None
    neural_guard_score: float = 0.0
    model_failed: bool = False
    ipi_poisoned_chunks: int = 0


class RetrievedChunk(BaseModel):
    doc_id: str
    lang: str
    text: str
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0
    rank: int = 1


class QueryRequest(BaseModel):
    text: Optional[str] = None
    audio_bytes: Optional[bytes] = None
    audio_path: Optional[str] = None
    language_hint: Optional[str] = "hi"
    enable_tts: bool = False  # Opt-in voice output (keeps benchmarks free of TTS latency)
    generation_mode: Optional[str] = None  # Override: "hybrid", "extractive", "llm"


class QueryResponse(BaseModel):
    query: str
    transcript: str
    detected_language: str
    answer: str
    is_declined: bool = False
    decline_reason: Optional[str] = None
    top_chunks: List[RetrievedChunk] = Field(default_factory=list)
    guardrails: GuardrailFlags = Field(default_factory=GuardrailFlags)
    stage_timings: List[StageTiming] = Field(default_factory=list)
    total_latency_ms: float = 0.0
    retrieval_latency_ms: float = 0.0
    # LLM generation metadata
    generation_mode: str = "extractive"
    llm_tokens_used: int = 0
    # TTS voice output
    audio_response_base64: Optional[str] = None
    tts_latency_ms: float = 0.0
