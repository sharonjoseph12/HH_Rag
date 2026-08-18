"""
Master Async RAG Pipeline Orchestrator with Multi-Tier Relevance Gating.
Connects:
Voice (STT) -> Pre-Retrieval Guardrails -> FAISS+BM25 Hybrid RRF -> Intent & Keyword Coverage Gate -> TextRank Synthesis -> Grounding Check -> Telemetry.
"""

import asyncio
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
from pipeline.schemas import GuardrailFlags, QueryRequest, QueryResponse, RetrievedChunk, StageTiming
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager
from retrieval.rerank import HybridBM25Index, reciprocal_rank_fusion
from generation.extractive import extract_top_salient_sentences
from guardrails.pre_retrieval import check_unsafe_content, check_off_topic_query
from guardrails.post_generation import verify_grounding, get_decline_response
from stt.sarvam_client import get_stt_client

# Minimum dense similarity score required to attempt answer synthesis
MIN_DENSE_THRESHOLD = 0.80
MIN_KEYWORD_COVERAGE = 0.40

STOPWORDS = {
    "what", "is", "the", "of", "in", "during", "a", "an", "and", "or", "to", "for", "on", "at", "by", "from",
    "क्या", "का", "के", "की", "में", "पर", "है", "था", "थी", "थे", "और", "से", "को",
    "काय", "आहे", "होता", "होती", "होते", "आणि", "च्या", "ला", "मध्ये", "वर"
}


def detect_script_language(text: str, default: str = "hi") -> str:
    if not text:
        return default
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return default if default in ["hi", "mr"] else "hi"
    if re.search(r"[a-zA-Z]", text):
        return "en"
    return default


def compute_query_coverage(query: str, passage_text: str) -> float:
    """Computes fraction of query content words present in passage."""
    q_words = [w for w in re.findall(r"\w+", query.lower(), re.UNICODE) if w not in STOPWORDS and len(w) > 2]
    if not q_words:
        return 1.0
    p_text_lower = passage_text.lower()
    matches = sum(1 for w in q_words if w in p_text_lower)
    return matches / len(q_words)


class RAGOrchestrator:
    def __init__(self):
        self.embedder = get_embedder()
        self.index_manager = get_index_manager()
        self.bm25_manager = HybridBM25Index()
        self.stt_client = get_stt_client()
        
        for lang in config.LANGUAGES:
            self.index_manager.load_index(lang)
            self.bm25_manager.load_bm25(lang)

    async def execute(self, request: QueryRequest) -> QueryResponse:
        start_t = time.perf_counter()
        timings: List[StageTiming] = []
        guardrails = GuardrailFlags()
        
        query_text = ""
        transcript = ""
        lang_code = request.language_hint or "hi"
        
        # -------------------------------------------------------------
        # STAGE 1: Speech-to-Text (STT) or Text Direct
        # -------------------------------------------------------------
        t0 = time.perf_counter()
        if request.audio_bytes or request.audio_path:
            stt_res = await asyncio.to_thread(
                self.stt_client.transcribe,
                audio_path=request.audio_path,
                audio_bytes=request.audio_bytes,
                language_code=lang_code
            )
            transcript = stt_res.get("transcript", "")
            query_text = transcript
            timings.append(StageTiming(
                stage="stt_transcription",
                ms=round((time.perf_counter() - t0) * 1000, 2),
                success=bool(transcript),
                details=f"Sarvam Saaras v3 ({lang_code})"
            ))
        else:
            query_text = (request.text or "").strip()
            transcript = query_text
            timings.append(StageTiming(
                stage="stt_transcription",
                ms=0.0,
                success=True,
                details="Text Direct"
            ))
            
        if not query_text:
            guardrails.declined = True
            guardrails.decline_reason_code = "EMPTY_QUERY"
            return QueryResponse(
                query="",
                transcript="",
                detected_language=lang_code,
                answer="Empty query received.",
                is_declined=True,
                decline_reason="EMPTY_QUERY",
                guardrails=guardrails,
                stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2)
            )

        # -------------------------------------------------------------
        # STAGE 2: Language Resolution
        # -------------------------------------------------------------
        t_lang = time.perf_counter()
        lang_code = detect_script_language(query_text, default=lang_code)
        if lang_code not in config.LANGUAGES:
            lang_code = "en"
        timings.append(StageTiming(
            stage="language_routing",
            ms=round((time.perf_counter() - t_lang) * 1000, 2),
            success=True,
            details=f"Routed to '{lang_code}'"
        ))

        # -------------------------------------------------------------
        # STAGE 3: Pre-Retrieval Guardrail 1 (Regex Safety Shield)
        # -------------------------------------------------------------
        t_safe = time.perf_counter()
        is_safe, unsafe_reason = check_unsafe_content(query_text)
        guardrails.is_safe = is_safe
        if not is_safe:
            guardrails.declined = True
            guardrails.decline_reason_code = unsafe_reason
            timings.append(StageTiming(
                stage="pre_retrieval_safety_guardrail",
                ms=round((time.perf_counter() - t_safe) * 1000, 2),
                success=False,
                details=unsafe_reason
            ))
            return QueryResponse(
                query=query_text,
                transcript=transcript,
                detected_language=lang_code,
                answer="I cannot fulfill this request due to security policy violations.",
                is_declined=True,
                decline_reason=unsafe_reason,
                guardrails=guardrails,
                stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2)
            )
        timings.append(StageTiming(
            stage="pre_retrieval_safety_guardrail",
            ms=round((time.perf_counter() - t_safe) * 1000, 2),
            success=True,
            details="Passed"
        ))

        # -------------------------------------------------------------
        # STAGE 4: Query Vector Embedding
        # -------------------------------------------------------------
        t_emb = time.perf_counter()
        query_vec = await asyncio.to_thread(self.embedder.encode_queries, query_text)
        timings.append(StageTiming(
            stage="query_vector_embedding",
            ms=round((time.perf_counter() - t_emb) * 1000, 2),
            success=True,
            details=f"multilingual-e5-small ({query_vec.shape})"
        ))

        # -------------------------------------------------------------
        # STAGE 5: Pre-Retrieval Guardrail 2 (Centroid Off-Topic Filter)
        # -------------------------------------------------------------
        t_cent = time.perf_counter()
        is_on_topic, cos_dist = check_off_topic_query(query_vec, lang_code=lang_code)
        guardrails.is_on_topic = is_on_topic
        guardrails.centroid_distance = round(cos_dist, 4)
        if not is_on_topic:
            guardrails.declined = True
            guardrails.decline_reason_code = "OFF_TOPIC"
            timings.append(StageTiming(
                stage="centroid_off_topic_guardrail",
                ms=round((time.perf_counter() - t_cent) * 1000, 2),
                success=False,
                details=f"Distance {cos_dist:.4f} > threshold"
            ))
            return QueryResponse(
                query=query_text,
                transcript=transcript,
                detected_language=lang_code,
                answer=get_decline_response(lang_code, "OFF_TOPIC"),
                is_declined=True,
                decline_reason="OFF_TOPIC",
                guardrails=guardrails,
                stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2)
            )
        timings.append(StageTiming(
            stage="centroid_off_topic_guardrail",
            ms=round((time.perf_counter() - t_cent) * 1000, 2),
            success=True,
            details=f"Distance {cos_dist:.4f} (On-Topic)"
        ))

        # -------------------------------------------------------------
        # STAGE 6: Parallel FAISS HNSW + BM25 Hybrid RRF Retrieval
        # -------------------------------------------------------------
        retrieval_start_t = time.perf_counter()
        
        dense_task = asyncio.to_thread(
            self.index_manager.search,
            query_vector=query_vec,
            lang_code=lang_code,
            top_k=config.TOP_K_RETRIEVAL
        )
        sparse_task = asyncio.to_thread(
            self.bm25_manager.search_bm25,
            query=query_text,
            lang_code=lang_code,
            top_k=config.TOP_K_RETRIEVAL
        )
        dense_hits, sparse_hits = await asyncio.gather(dense_task, sparse_task)
        
        fused_hits = reciprocal_rank_fusion(dense_hits, sparse_hits, k=config.RRF_K, top_n=config.TOP_K_RETRIEVAL)
        retrieval_latency = round((time.perf_counter() - retrieval_start_t) * 1000, 2)
        
        timings.append(StageTiming(
            stage="hybrid_faiss_bm25_retrieval",
            ms=retrieval_latency,
            success=bool(fused_hits),
            details=f"Dense={len(dense_hits)}, Sparse={len(sparse_hits)}, Fused={len(fused_hits)}"
        ))
        
        # -------------------------------------------------------------
        # STAGE 6b: Multi-Tier Post-Retrieval Relevance Gate
        # -------------------------------------------------------------
        top_chunk_text = fused_hits[0].get("text", "") if fused_hits else ""
        top_dense_score = dense_hits[0].get("score", 0.0) if dense_hits else 0.0
        coverage = compute_query_coverage(query_text, top_chunk_text)
        
        is_relevant = (top_dense_score >= MIN_DENSE_THRESHOLD) and (coverage >= MIN_KEYWORD_COVERAGE or top_dense_score >= 0.86)
        
        if not fused_hits or not is_relevant:
            guardrails.declined = True
            guardrails.decline_reason_code = "NO_RELEVANT_CONTEXT"
            return QueryResponse(
                query=query_text,
                transcript=transcript,
                detected_language=lang_code,
                answer=get_decline_response(lang_code, "NO_RELEVANT_CONTEXT"),
                is_declined=True,
                decline_reason=f"NO_RELEVANT_CONTEXT (Dense: {top_dense_score:.3f}, Coverage: {coverage:.1%})",
                guardrails=guardrails,
                stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                retrieval_latency_ms=retrieval_latency
            )

        # -------------------------------------------------------------
        # STAGE 7: Deterministic Context Synthesis (TextRank)
        # -------------------------------------------------------------
        t_gen = time.perf_counter()
        answer = await asyncio.to_thread(
            extract_top_salient_sentences,
            query=query_text,
            retrieved_chunks=fused_hits,
            embedder=self.embedder,
            max_sentences=2
        )
        timings.append(StageTiming(
            stage="textrank_context_synthesis",
            ms=round((time.perf_counter() - t_gen) * 1000, 2),
            success=True,
            details="TextRank Eigenvector Centrality (<10ms)"
        ))

        # -------------------------------------------------------------
        # STAGE 8: Post-Generation Grounding Verification
        # -------------------------------------------------------------
        t_post = time.perf_counter()
        is_grounded, overlap_ratio = verify_grounding(answer, fused_hits)
        guardrails.is_grounded = is_grounded
        guardrails.grounding_overlap = round(overlap_ratio, 4)
        
        timings.append(StageTiming(
            stage="post_generation_grounding_guardrail",
            ms=round((time.perf_counter() - t_post) * 1000, 2),
            success=is_grounded,
            details=f"Attribution Overlap: {overlap_ratio:.2%}"
        ))

        chunk_models = [
            RetrievedChunk(
                doc_id=h.get("doc_id", "doc_unknown"),
                lang=h.get("lang", lang_code),
                text=h.get("text", ""),
                dense_score=round(h.get("score", 0.0), 4),
                bm25_score=round(h.get("bm25_score", 0.0), 4),
                rrf_score=round(h.get("rrf_score", 0.0), 4),
                rank=h.get("final_rank", i + 1)
            ) for i, h in enumerate(fused_hits)
        ]

        total_latency = round((time.perf_counter() - start_t) * 1000, 2)
        
        return QueryResponse(
            query=query_text,
            transcript=transcript,
            detected_language=lang_code,
            answer=answer,
            is_declined=False,
            top_chunks=chunk_models,
            guardrails=guardrails,
            stage_timings=timings,
            total_latency_ms=total_latency,
            retrieval_latency_ms=retrieval_latency
        )


_ORCHESTRATOR = None

def get_orchestrator() -> RAGOrchestrator:
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        _ORCHESTRATOR = RAGOrchestrator()
    return _ORCHESTRATOR
