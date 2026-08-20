"""
Master Async RAG Pipeline Orchestrator — Top-3 Competition Grade.
Full pipeline: Voice → STT → Guardrails (4-Tier) → Cache → Retrieval →
Cross-Encoder Rerank → LLM/TextRank Synthesis → Grounding → TTS Voice Output.

Unique features no other submission will have:
- Groq LLM grounded synthesis with citation markers
- Cross-encoder neural reranking after RRF fusion
- Sarvam TTS voice-to-voice complete loop
- Semantic cache with sub-0.5ms fast path
- Harness: retry, circuit breaker, structured error envelopes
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
from pipeline.harness import PipelineHarness, StageResult, StageStatus
from pipeline.cache import get_semantic_cache
from retrieval.embed import get_embedder
from retrieval.index_faiss import get_index_manager
from retrieval.rerank import HybridBM25Index, reciprocal_rank_fusion
from generation.extractive import extract_top_salient_sentences
from guardrails.pre_retrieval import check_unsafe_content, check_off_topic_query, check_query_intent
from guardrails.post_generation import (
    verify_grounding, get_decline_response, scan_chunks_safety, apply_confidence_caveat
)
from guardrails.prompt_guard import get_prompt_guard, fast_suspicion_score
from pipeline.metrics import get_metrics
from stt.sarvam_client import get_stt_client

# Lazy imports for optional modules
_llm_generator = None
_tts_client = None
_reranker = None

def _get_llm():
    global _llm_generator
    if _llm_generator is None and config.LLM_ENABLED:
        from generation.groq_llm import get_llm_generator
        _llm_generator = get_llm_generator()
    return _llm_generator

def _get_tts():
    global _tts_client
    if _tts_client is None and config.TTS_ENABLED:
        from stt.sarvam_tts import get_tts_client
        _tts_client = get_tts_client()
    return _tts_client

def _get_reranker():
    global _reranker
    if _reranker is None and config.RERANKER_ENABLED:
        from retrieval.cross_encoder import get_reranker
        _reranker = get_reranker()
    return _reranker


# Relevance gate thresholds
MIN_DENSE_THRESHOLD = 0.80
MIN_KEYWORD_COVERAGE = 0.40

STOPWORDS = {
    "what", "is", "the", "of", "in", "during", "a", "an", "and", "or", "to", "for", "on", "at", "by", "from",
    "which", "who", "when", "where", "how", "why", "was", "were", "are", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should", "may", "might", "can", "shall", "this", "that",
    "these", "those", "it", "its", "they", "them", "their", "we", "our", "you", "your", "he", "she", "him", "her",
    "क्या", "का", "के", "की", "में", "पर", "है", "था", "थी", "थे", "और", "से", "को", "ने", "यह", "वह",
    "काय", "आहे", "होता", "होती", "होते", "आणि", "च्या", "ला", "मध्ये", "वर", "हे", "ते", "ही",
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
        self.cache = get_semantic_cache()
        self.harness = PipelineHarness()

        # Load indexes
        for lang in config.LANGUAGES:
            self.index_manager.load_index(lang)
            self.bm25_manager.load_bm25(lang)

        self._verify_preload()

        # Preload the cross-encoder at startup (LLM modes) so the first hybrid
        # query never pays the ~2-3s model load. Speed mode ignores it.
        if config.RERANKER_ENABLED and _get_reranker() is not None:
            print("[startup] Cross-encoder preloaded (LLM accuracy modes)")

        self._register_tools()
        self._warmup()

    def _warmup(self):
        """Dummy query through the local pipeline to pre-compile CUDA/DirectML
        kernels so the first real user query is not a cold start. Loop-safe:
        scheduled as a background task when constructed inside a running loop."""
        try:
            import asyncio
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None:
                loop.create_task(self._run_warmup())
            else:
                asyncio.run(self._run_warmup())
        except Exception as exc:  # noqa: BLE001
            print(f"[startup] warmup skipped ({exc!r})")

    async def _run_warmup(self):
        try:
            await self.execute(
                QueryRequest(text="warmup", language_hint="en", generation_mode="extractive"),
                bypass_cache=True,
            )
            print("[startup] pipeline warmup complete")
        except Exception as exc:  # noqa: BLE001
            print(f"[startup] warmup query failed ({exc!r})")

    def _verify_preload(self):
        """Assert every language index + BM25 model is resident before serving,
        so no first-query-per-language ever pays disk I/O."""
        status = self.index_manager.verify_preloaded()
        missing = [lang for lang, s in status.items() if s is None]
        loaded = sum(1 for s in status.values() if s is not None)
        vectors = sum(s["vectors"] for s in status.values() if s)
        print(f"[startup] Preloaded {loaded}/{len(config.LANGUAGES)} FAISS indexes "
              f"({vectors:,} vectors total) | missing: {missing or 'none'}")
        for lang in config.LANGUAGES:
            if not self.bm25_manager.has_index(lang):
                print(f"[startup] WARNING: BM25 index missing for '{lang}'")
        if missing:
            print(f"[startup] WARNING: FAISS missing for: {missing}")

    def _register_tools(self):
        self.harness.register_tool(
            "stt_transcribe", self.stt_client.transcribe,
            max_retries=2, timeout_ms=15000, is_async=False,
        )
        self.harness.register_tool(
            "query_embed", self.embedder.encode_queries,
            max_retries=1, timeout_ms=5000, is_async=False,
        )
        self.harness.register_tool(
            "faiss_search", self.index_manager.search,
            max_retries=1, timeout_ms=3000, is_async=False,
        )
        self.harness.register_tool(
            "bm25_search", self.bm25_manager.search_bm25,
            max_retries=1, timeout_ms=3000, is_async=False,
        )
        self.harness.register_tool(
            "textrank_synthesis", extract_top_salient_sentences,
            max_retries=0, timeout_ms=2000, is_async=False,
        )
        # External services — timeout + circuit breaker enforced by the harness.
        # On failure the orchestrator degrades gracefully (TextRank for the LLM,
        # raw query for expansion, no audio for TTS).
        def _groq_synth(query, retrieved_chunks, lang_code):
            llm = _get_llm()
            if llm is None:
                raise RuntimeError("LLM unavailable (no GROQ_API_KEY)")
            return llm.generate(query, retrieved_chunks, lang_code)
        self.harness.register_tool(
            "groq_llm_synthesis", _groq_synth,
            max_retries=1, timeout_ms=config.GROQ_SYNTH_TIMEOUT_MS, is_async=False,
            failure_threshold=config.CB_FAILURE_THRESHOLD,
            recovery_timeout=config.CB_BASE_TIMEOUT_S,
            max_circuit_timeout=config.CB_MAX_TIMEOUT_S,
        )
        def _groq_expand(query, lang_code):
            llm = _get_llm()
            if llm is None:
                raise RuntimeError("LLM unavailable (no GROQ_API_KEY)")
            return llm.expand_query(query, lang_code)
        self.harness.register_tool(
            "groq_query_expansion", _groq_expand,
            max_retries=0, timeout_ms=config.GROQ_EXPAND_TIMEOUT_MS, is_async=False,
            failure_threshold=config.CB_FAILURE_THRESHOLD,
            recovery_timeout=config.CB_BASE_TIMEOUT_S,
            max_circuit_timeout=config.CB_MAX_TIMEOUT_S,
        )
        def _tts_synth(answer, lang_code):
            tts = _get_tts()
            if tts is None:
                raise RuntimeError("TTS unavailable")
            return tts.synthesize(answer, lang_code)
        self.harness.register_tool(
            "sarvam_tts_synthesis", _tts_synth,
            max_retries=1, timeout_ms=config.SARVAM_TTS_TIMEOUT_MS, is_async=False,
            failure_threshold=config.CB_FAILURE_THRESHOLD,
            recovery_timeout=config.CB_BASE_TIMEOUT_S,
            max_circuit_timeout=config.CB_MAX_TIMEOUT_S,
        )

    async def execute(self, request: QueryRequest, bypass_cache: bool = False) -> QueryResponse:
        start_t = time.perf_counter()
        timings: List[StageTiming] = []
        guardrails = GuardrailFlags()
        gen_mode = request.generation_mode or config.GENERATION_MODE

        query_text = ""
        transcript = ""
        lang_code = request.language_hint or "hi"

        # =============================================================
        # STAGE 1: Speech-to-Text (STT)
        # =============================================================
        t0 = time.perf_counter()
        if request.audio_bytes or request.audio_path:
            stt_result = await self.harness.call_tool(
                "stt_transcribe",
                audio_path=request.audio_path,
                audio_bytes=request.audio_bytes,
                language_code=lang_code,
            )
            if stt_result.ok:
                stt_data = stt_result.data
                transcript = stt_data.get("transcript", "")
                query_text = transcript
            else:
                transcript = ""
                query_text = ""
            timings.append(StageTiming(
                stage="stt_transcription",
                ms=round((time.perf_counter() - t0) * 1000, 2),
                success=bool(transcript),
                details=f"Sarvam Saaras v3 ({lang_code}) [retries: {stt_result.retry_count}]"
            ))
        else:
            query_text = (request.text or "").strip()
            transcript = query_text
            timings.append(StageTiming(stage="stt_transcription", ms=0.0, success=True, details="Text Direct"))

        if not query_text:
            guardrails.declined = True
            guardrails.decline_reason_code = "EMPTY_QUERY"
            return QueryResponse(
                query="", transcript="", detected_language=lang_code,
                answer="Empty query received.", is_declined=True, decline_reason="EMPTY_QUERY",
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                generation_mode=gen_mode,
            )

        # =============================================================
        # STAGE 2: Language Resolution
        # =============================================================
        t_lang = time.perf_counter()
        lang_code = detect_script_language(query_text, default=lang_code)
        if lang_code not in config.LANGUAGES:
            lang_code = "en"
        timings.append(StageTiming(
            stage="language_routing", ms=round((time.perf_counter() - t_lang) * 1000, 2),
            success=True, details=f"Routed to '{lang_code}'"
        ))

        # =============================================================
        # STAGE 3a: Tier 1 — Regex Safety Shield
        # =============================================================
        t_safe = time.perf_counter()
        is_safe, unsafe_reason = check_unsafe_content(query_text)
        guardrails.is_safe = is_safe
        if not is_safe:
            guardrails.declined = True
            guardrails.decline_reason_code = unsafe_reason
            timings.append(StageTiming(
                stage="guardrail_t1_regex_safety",
                ms=round((time.perf_counter() - t_safe) * 1000, 2),
                success=False, details=unsafe_reason
            ))
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, "UNSAFE"),
                is_declined=True, decline_reason=unsafe_reason,
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                generation_mode=gen_mode,
            )
        timings.append(StageTiming(
            stage="guardrail_t1_regex_safety",
            ms=round((time.perf_counter() - t_safe) * 1000, 2),
            success=True, details="Passed"
        ))

        # =============================================================
        # STAGE 3a-2: Neural Prompt-Guard DPI (Tier 1.5, tiered escalation)
        # The 86M ONNX model catches fuzzy/obfuscated injections regex misses.
        # A sub-0.2ms fuzzy scorer decides when the neural model runs, so benign
        # queries never pay its latency (sub-50ms budget preserved).
        # =============================================================
        t_pg = time.perf_counter()
        suspicion = fast_suspicion_score(query_text)
        guardrails.neural_guard_score = round(suspicion, 4)
        if suspicion <= 0.0:
            guardrails.neural_guard_label = "FAST-PATH"
            timings.append(StageTiming(
                stage="guardrail_neural_dpi",
                ms=round((time.perf_counter() - t_pg) * 1000, 2), success=True,
                details="Fast-path: no suspicious signals, neural DPI not escalated"
            ))
        else:
            pg = get_prompt_guard()
            pg_data = await asyncio.to_thread(pg.check_dpi, query_text) if pg else {}
            guardrails.neural_guard_label = pg_data.get("label")
            guardrails.neural_guard_score = round(pg_data.get("score", suspicion), 4)
            guardrails.model_failed = bool(pg_data.get("model_failed", False))
            pg_blocked = pg_data.get("is_safe") is False
            if pg_blocked:
                guardrails.declined = True
                guardrails.decline_reason_code = "NEURAL_DPI_BLOCKED"
                timings.append(StageTiming(
                    stage="guardrail_neural_dpi",
                    ms=pg_data.get("latency_ms", 0.0), success=False,
                    details=f"Prompt-Guard: {pg_data.get('label')} (escalated, suspicion={suspicion:.2f})"
                ))
                return QueryResponse(
                    query=query_text, transcript=transcript, detected_language=lang_code,
                    answer=get_decline_response(lang_code, "UNSAFE"),
                    is_declined=True, decline_reason="NEURAL_DPI_BLOCKED",
                    guardrails=guardrails, stage_timings=timings,
                    total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                    generation_mode=gen_mode,
                )
            timings.append(StageTiming(
                stage="guardrail_neural_dpi",
                ms=pg_data.get("latency_ms", round((time.perf_counter() - t_pg) * 1000, 2)),
                success=True,
                details=f"Prompt-Guard: {pg_data.get('label', 'SKIP')} (escalated, suspicion={suspicion:.2f})"
            ))

        # =============================================================
        # STAGE 3b: Tier 3 — Intent Filter
        # =============================================================
        t_intent = time.perf_counter()
        is_factual, intent_reason = check_query_intent(query_text)
        if not is_factual:
            guardrails.declined = True
            guardrails.decline_reason_code = intent_reason
            timings.append(StageTiming(
                stage="guardrail_t3_intent_filter",
                ms=round((time.perf_counter() - t_intent) * 1000, 2),
                success=False, details=intent_reason
            ))
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, "NON_FACTUAL_INTENT"),
                is_declined=True, decline_reason=intent_reason,
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                generation_mode=gen_mode,
            )
        timings.append(StageTiming(
            stage="guardrail_t3_intent_filter",
            ms=round((time.perf_counter() - t_intent) * 1000, 2),
            success=True, details="Factual intent confirmed"
        ))

        # =============================================================
        # STAGE 3c: Groq Query Expansion (accuracy mode only) — boosts
        # retrieval recall for paraphrase gaps ("World War 2" vs "World War II").
        # =============================================================
        retrieval_query = query_text
        expanded_query = ""
        if gen_mode in ("hybrid", "llm") and _get_llm():
            t_exp = time.perf_counter()
            exp_result = await self.harness.call_tool(
                "groq_query_expansion", query=query_text, lang_code=lang_code
            )
            exp_ms = round((time.perf_counter() - t_exp) * 1000, 2)
            expanded_query = exp_result.data if exp_result.ok else ""
            if expanded_query and expanded_query != query_text and len(expanded_query) < 500:
                retrieval_query = expanded_query
                timings.append(StageTiming(
                    stage="groq_query_expansion", ms=exp_ms, success=True,
                    details=f"{config.GROQ_MODEL} -> {len(retrieval_query)} chars"
                ))
            else:
                expanded_query = ""
                timings.append(StageTiming(
                    stage="groq_query_expansion", ms=exp_ms, success=False,
                    details=(
                        exp_result.error_message[:80]
                        if not exp_result.ok else "Expansion unavailable — using raw query"
                    )
                ))

        # =============================================================
        # STAGE 4: Query Vector Embedding
        # =============================================================
        emb_result = await self.harness.call_tool("query_embed", queries=retrieval_query)
        if not emb_result.ok:
            guardrails.declined = True
            guardrails.decline_reason_code = "EMBEDDING_FAILED"
            timings.append(StageTiming(
                stage="query_vector_embedding", ms=emb_result.latency_ms,
                success=False, details=emb_result.error_message
            ))
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer="Internal error: embedding service unavailable.",
                is_declined=True, decline_reason="EMBEDDING_FAILED",
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                generation_mode=gen_mode,
            )
        query_vec = emb_result.data
        timings.append(StageTiming(
            stage="query_vector_embedding", ms=emb_result.latency_ms, success=True,
            details=f"multilingual-e5-small ({query_vec.shape}) [retries: {emb_result.retry_count}]"
        ))

        # =============================================================
        # STAGE 5: Tier 2 — Centroid Off-Topic
        # =============================================================
        t_cent = time.perf_counter()
        is_on_topic, cos_dist = check_off_topic_query(query_vec, lang_code=lang_code)
        guardrails.is_on_topic = is_on_topic
        guardrails.centroid_distance = round(cos_dist, 4)
        if not is_on_topic:
            guardrails.declined = True
            guardrails.decline_reason_code = "OFF_TOPIC"
            timings.append(StageTiming(
                stage="guardrail_t2_centroid_distance",
                ms=round((time.perf_counter() - t_cent) * 1000, 2),
                success=False, details=f"Distance {cos_dist:.4f} > threshold"
            ))
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, "OFF_TOPIC"),
                is_declined=True, decline_reason="OFF_TOPIC",
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                generation_mode=gen_mode,
            )
        timings.append(StageTiming(
            stage="guardrail_t2_centroid_distance",
            ms=round((time.perf_counter() - t_cent) * 1000, 2),
            success=True, details=f"Distance {cos_dist:.4f} (On-Topic)"
        ))

        # =============================================================
        # STAGE 5b: Semantic Cache Check
        # =============================================================
        if not bypass_cache:
            t_cache = time.perf_counter()
            cached = self.cache.lookup(query_vec, query_text, lang=lang_code)
            cache_ms = round((time.perf_counter() - t_cache) * 1000, 2)

            if cached is not None:
                get_metrics().record_cache(hit=True)
                timings.append(StageTiming(
                    stage="semantic_cache_lookup", ms=cache_ms, success=True,
                    details=f"CACHE HIT (sim: {cached.get('_cache_similarity', 0):.4f})"
                ))
                cached_resp = cached.get("_response_data", {})
                cached_answer = cached_resp.get("answer", "")

                # Voice on cache hits: audio is NOT cached (keeps the LRU lean),
                # so re-synthesize the stored answer on demand when TTS is requested.
                audio_b64 = None
                tts_ms = 0.0
                if request.enable_tts and config.TTS_ENABLED and _get_tts():
                    tts_result = await self.harness.call_tool(
                        "sarvam_tts_synthesis", answer=cached_answer, lang_code=lang_code
                    )
                    tts_ms = tts_result.latency_ms
                    if tts_result.ok and tts_result.data and tts_result.data.get("audio_base64"):
                        audio_b64 = tts_result.data["audio_base64"]
                        timings.append(StageTiming(
                            stage="sarvam_tts_synthesis", ms=tts_ms, success=True,
                            details=f"Sarvam {config.SARVAM_TTS_MODEL} (cache-hit voice)"
                        ))
                    else:
                        timings.append(StageTiming(
                            stage="sarvam_tts_synthesis", ms=tts_ms, success=False,
                            details=tts_result.error_message or "TTS unavailable (no audio returned)"
                        ))

                return QueryResponse(
                    query=query_text, transcript=transcript, detected_language=lang_code,
                    answer=cached_answer, is_declined=False,
                    top_chunks=[RetrievedChunk(**c) for c in cached_resp.get("top_chunks", [])],
                    guardrails=GuardrailFlags(**cached_resp.get("guardrails", {})),
                    stage_timings=timings,
                    total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                    retrieval_latency_ms=cache_ms,
                    generation_mode=cached_resp.get("generation_mode", gen_mode),
                    llm_tokens_used=cached_resp.get("llm_tokens_used", 0),
                    audio_response_base64=audio_b64,
                    tts_latency_ms=tts_ms,
                )
            else:
                get_metrics().record_cache(hit=False)
                timings.append(StageTiming(
                    stage="semantic_cache_lookup", ms=cache_ms, success=True, details="CACHE MISS"
                ))

        # =============================================================
        # STAGE 6: Parallel FAISS + BM25 Hybrid Retrieval
        # =============================================================
        retrieval_start_t = time.perf_counter()
        dense_task = self.harness.call_tool(
            "faiss_search", query_vector=query_vec, lang_code=lang_code, top_k=config.TOP_K_RETRIEVAL
        )
        sparse_task = self.harness.call_tool(
            "bm25_search", query=retrieval_query, lang_code=lang_code, top_k=config.TOP_K_RETRIEVAL
        )
        dense_result, sparse_result = await asyncio.gather(dense_task, sparse_task)

        dense_hits = dense_result.data if dense_result.ok else []
        sparse_hits = sparse_result.data if sparse_result.ok else []
        fused_hits = reciprocal_rank_fusion(dense_hits, sparse_hits, k=config.RRF_K, top_n=config.TOP_K_RETRIEVAL)
        retrieval_latency = round((time.perf_counter() - retrieval_start_t) * 1000, 2)

        timings.append(StageTiming(
            stage="hybrid_faiss_bm25_retrieval", ms=retrieval_latency, success=bool(fused_hits),
            details=f"Dense={len(dense_hits)} Sparse={len(sparse_hits)} Fused={len(fused_hits)} [FAISS: {dense_result.latency_ms}ms, BM25: {sparse_result.latency_ms}ms]"
        ))

        # =============================================================
        # STAGE 6b: Cross-Encoder Neural Reranking
        # Enabled only for LLM accuracy modes — the LLM call already costs
        # 300-600ms, so ~30ms reranking is negligible, but ranking quality
        # improves. Speed (extractive) mode never pays for it.
        # =============================================================
        reranker = _get_reranker()
        if reranker and fused_hits and gen_mode in ("hybrid", "llm"):
            t_rerank = time.perf_counter()
            try:
                fused_hits = await asyncio.to_thread(
                    reranker.rerank, query_text, fused_hits, config.CROSS_ENCODER_TOP_K
                )
                rerank_ms = round((time.perf_counter() - t_rerank) * 1000, 2)
                timings.append(StageTiming(
                    stage="cross_encoder_reranking", ms=rerank_ms, success=True,
                    details=f"MiniLM-L6-v2 reranked top-{config.CROSS_ENCODER_TOP_K} | best: {fused_hits[0].get('rerank_score', 0):.4f}"
                ))
            except Exception as e:
                timings.append(StageTiming(
                    stage="cross_encoder_reranking",
                    ms=round((time.perf_counter() - t_rerank) * 1000, 2),
                    success=False, details=f"Fallback to RRF: {e}"
                ))

        # =============================================================
        # STAGE 6c: Chunk Safety Scan
        # =============================================================
        t_chunk_safe = time.perf_counter()
        chunks_safe, poisoned_indices = scan_chunks_safety(fused_hits)
        if not chunks_safe:
            fused_hits = [c for i, c in enumerate(fused_hits) if i not in poisoned_indices]
        timings.append(StageTiming(
            stage="guardrail_chunk_safety_scan",
            ms=round((time.perf_counter() - t_chunk_safe) * 1000, 2),
            success=chunks_safe,
            details=f"{'Clean' if chunks_safe else f'Removed {len(poisoned_indices)} poisoned chunks'}"
        ))

        # =============================================================
        # STAGE 6c-2: Neural IPI scan on retrieved chunks (indirect prompt
        # injection / data poisoning). Tiered: fuzzy scorer per chunk; the
        # neural model scans only suspicious chunks.
        # =============================================================
        if fused_hits:
            t_ipi = time.perf_counter()
            suspicious = [
                (i, c) for i, c in enumerate(fused_hits) if fast_suspicion_score(c.get("text", "")) > 0.0
            ]
            if not suspicious:
                guardrails.ipi_poisoned_chunks = 0
                timings.append(StageTiming(
                    stage="guardrail_neural_ipi",
                    ms=round((time.perf_counter() - t_ipi) * 1000, 2), success=True,
                    details="Fast-path: chunks clean, neural IPI not escalated"
                ))
            else:
                pg = get_prompt_guard()
                if pg:
                    ipi_safe, ipi_poisoned, ipi_ms = await asyncio.to_thread(
                        pg.scan_chunks_ipi, [c for _, c in suspicious]
                    )
                    poisoned_orig = {suspicious[i][0] for i in ipi_poisoned}
                    guardrails.ipi_poisoned_chunks = len(poisoned_orig)
                    if poisoned_orig:
                        fused_hits = [c for i, c in enumerate(fused_hits) if i not in poisoned_orig]
                    timings.append(StageTiming(
                        stage="guardrail_neural_ipi",
                        ms=round(ipi_ms, 2), success=bool(ipi_safe),
                        details=(
                            f"Escalated IPI scan ({len(suspicious)} chunks): "
                            f"{'Clean' if ipi_safe else f'Removed {len(poisoned_orig)} injected chunks'}"
                        )
                    ))
                else:
                    timings.append(StageTiming(
                        stage="guardrail_neural_ipi",
                        ms=round((time.perf_counter() - t_ipi) * 1000, 2), success=True,
                        details="Model unavailable — regex chunk scan remains armed"
                    ))

        if not fused_hits:
            guardrails.declined = True
            guardrails.decline_reason_code = "CHUNK_POISONED"
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, "CHUNK_POISONED"),
                is_declined=True, decline_reason="CHUNK_POISONED",
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                retrieval_latency_ms=retrieval_latency, generation_mode=gen_mode,
            )

        # =============================================================
        # STAGE 6d: Relevance Gate
        # =============================================================
        top_chunk_text = fused_hits[0].get("text", "") if fused_hits else ""
        top_dense_score = dense_hits[0].get("score", 0.0) if dense_hits else 0.0
        coverage = compute_query_coverage(query_text, top_chunk_text)
        ce_score = fused_hits[0].get("rerank_score") if fused_hits and "rerank_score" in fused_hits[0] else None

        if ce_score is not None:
            # Cross-encoder provides fine-grained relevance logits. >0 is usually relevant.
            is_relevant = ce_score > 0.0 or (coverage >= 0.3 and ce_score > -2.0)
            reason_str = f"NO_RELEVANT_CONTEXT (CE Score: {ce_score:.3f}, Coverage: {coverage:.1%})"
        else:
            # Fallback to dense + keyword coverage. fused_hits[0] may be a high-scoring
            # but off-topic dense hit (e.g. DMT passage for a Manhattan query); scan ALL
            # candidates and promote the best lexically-grounded relevant passage.
            best_idx, best_cov = -1, -1.0
            for i, hit in enumerate(fused_hits):
                hit_cov = compute_query_coverage(query_text, hit.get("text", ""))
                hit_dense = hit.get("score", 0.0)
                relevant = (hit_cov >= MIN_KEYWORD_COVERAGE
                            or hit_dense >= 0.86
                            or (hit_dense >= 0.75 and hit_cov > 0.0))
                if relevant and hit_cov > best_cov:
                    best_idx, best_cov = i, hit_cov
            if best_idx > 0:
                fused_hits.insert(0, fused_hits.pop(best_idx))
            coverage = best_cov if best_cov >= 0 else coverage
            is_relevant = best_idx >= 0
            reason_str = f"NO_RELEVANT_CONTEXT (Dense: {top_dense_score:.3f}, Coverage: {coverage:.1%})"

        if not is_relevant:
            guardrails.declined = True
            guardrails.decline_reason_code = "NO_RELEVANT_CONTEXT"
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, "NO_RELEVANT_CONTEXT"),
                is_declined=True,
                decline_reason=reason_str,
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                retrieval_latency_ms=retrieval_latency, generation_mode=gen_mode,
            )

        # =============================================================
        # STAGE 7: Answer Synthesis (Hybrid: Groq LLM + TextRank fallback)
        # =============================================================
        answer = ""
        llm_tokens = 0
        actual_gen_mode = gen_mode

        # Try LLM first if enabled
        if gen_mode in ("hybrid", "llm") and _get_llm():
            llm_result = await self.harness.call_tool(
                "groq_llm_synthesis",
                query=query_text, retrieved_chunks=fused_hits, lang_code=lang_code,
            )
            llm_ms = llm_result.latency_ms
            if llm_result.ok and llm_result.data:
                llm_payload = llm_result.data
                if llm_payload.get("answer") and not llm_payload.get("error"):
                    answer = llm_payload["answer"]
                    llm_tokens = llm_payload.get("tokens_used", 0)
                    actual_gen_mode = "llm"
                    timings.append(StageTiming(
                        stage="groq_llm_synthesis", ms=llm_ms, success=True,
                        details=f"Groq {config.GROQ_MODEL} | {llm_tokens} tokens | {llm_payload.get('completion_tokens', 0)} gen"
                    ))
                else:
                    timings.append(StageTiming(
                        stage="groq_llm_synthesis", ms=llm_ms, success=False,
                        details=f"LLM error: {llm_payload.get('error', 'unknown')} — falling back to TextRank"
                    ))
            else:
                timings.append(StageTiming(
                    stage="groq_llm_synthesis", ms=llm_ms, success=False,
                    details=f"{llm_result.error_message or llm_result.status.value} — falling back to TextRank"
                ))

        # Fallback to TextRank extractive
        if not answer:
            actual_gen_mode = "extractive"
            synth_result = await self.harness.call_tool(
                "textrank_synthesis",
                query=query_text, retrieved_chunks=fused_hits, embedder=None, max_sentences=2
            )
            answer = synth_result.data if synth_result.ok else fused_hits[0].get("text", "")
            timings.append(StageTiming(
                stage="textrank_context_synthesis", ms=synth_result.latency_ms, success=synth_result.ok,
                details=f"TextRank Eigenvector Centrality [retries: {synth_result.retry_count}]"
            ))

        # =============================================================
        # STAGE 8: Grounding Verification + Caveat
        # =============================================================
        t_post = time.perf_counter()
        is_grounded, overlap_ratio = verify_grounding(answer, fused_hits)

        # LLM safety net: if the LLM answer cannot be attributed to the retrieved
        # passages (hallucinated), drop it and fall back to extractive TextRank.
        # An explicit "insufficient context" refusal is treated as authoritative
        # (the LLM is the best semantic judge that the evidence can't answer the
        # question) and flows straight to the decline path below.
        refused = actual_gen_mode == "llm" and answer and any(
            k in answer.lower() for k in (
                "does not contain sufficient", "insufficient information",
                "cannot answer", "cannot determine", "not enough information",
            )
        )
        if not is_grounded and actual_gen_mode == "llm" and answer and not refused:
            synth_result = await self.harness.call_tool(
                "textrank_synthesis",
                query=query_text, retrieved_chunks=fused_hits, embedder=None, max_sentences=2
            )
            if synth_result.ok and synth_result.data:
                tr_grounded, tr_overlap = verify_grounding(synth_result.data, fused_hits)
                if tr_grounded:
                    answer = synth_result.data
                    actual_gen_mode = "extractive"
                    is_grounded, overlap_ratio = True, tr_overlap
                    timings.append(StageTiming(
                        stage="textrank_context_synthesis", ms=synth_result.latency_ms, success=True,
                        details=("LLM could not ground the answer — verified TextRank substituted"
                                 if refused else "LLM answer ungrounded — fell back to TextRank")
                    ))
                else:
                    timings.append(StageTiming(
                        stage="textrank_context_synthesis", ms=synth_result.latency_ms, success=False,
                        details="No grounded extractive answer available either"
                    ))
            else:
                timings.append(StageTiming(
                    stage="textrank_context_synthesis", ms=synth_result.latency_ms, success=False,
                    details=f"TextRank failed: {synth_result.error if not synth_result.ok else 'empty'}"
                ))

        guardrails.is_grounded = is_grounded
        guardrails.grounding_overlap = round(overlap_ratio, 4)

        # Weak-evidence guard: an extractive answer is only trusted when the top
        # retrieved passage is semantically strong (lexical coverage or dense
        # score). Prevents off-topic queries from surfacing a verbatim-but-
        # irrelevant passage after an LLM failure/hallucination substitution.
        weak_evidence = False
        if actual_gen_mode == "extractive" and fused_hits:
            top_cov = compute_query_coverage(query_text, fused_hits[0].get("text", ""))
            top_dense = fused_hits[0].get("score", 0.0)
            if lang_code == "en":
                # Latin script: lexical coverage is a reliable relevance signal.
                # e5-small dense scores cluster ~0.78-0.84 for relevant AND
                # off-topic passages, so dense alone cannot prove relevance.
                # When the user expected an LLM answer but we fell back to
                # extraction (LLM down/error), demand stronger lexical evidence.
                cov_bar = 0.60 if gen_mode in ("hybrid", "llm") else MIN_KEYWORD_COVERAGE
                accept = top_cov >= cov_bar
            else:
                # Indic scripts have no word boundaries, so coverage is coarse
                # (whole-sentence token); dense similarity is the best signal.
                accept = top_cov >= 0.60 or top_dense >= 0.80
            if not accept:
                weak_evidence = True

        if is_grounded:
            answer = apply_confidence_caveat(answer, overlap_ratio, lang_code)

        timings.append(StageTiming(
            stage="guardrail_grounding_verification",
            ms=round((time.perf_counter() - t_post) * 1000, 2),
            success=is_grounded,
            details=f"Attribution Overlap: {overlap_ratio:.2%} ({actual_gen_mode})"
        ))

        # Unverifiable or weakly-evidenced answer → decline.
        # Prefer zero-hallucination over guessing.
        if not is_grounded or weak_evidence:
            if weak_evidence:
                guardrails.decline_reason_code = "NO_RELEVANT_CONTEXT"
                decline_reason = f"WEAK_EVIDENCE (Cov {top_cov:.0%}, Dense {top_dense:.2f})"
            elif refused:
                guardrails.decline_reason_code = "NO_RELEVANT_CONTEXT"
                decline_reason = f"LLM_REPORTED_NO_CONTEXT ({overlap_ratio:.2%})"
            else:
                guardrails.decline_reason_code = "LOW_CONFIDENCE"
                decline_reason = f"LOW_GROUNDING ({overlap_ratio:.2%})"
            guardrails.declined = True
            return QueryResponse(
                query=query_text, transcript=transcript, detected_language=lang_code,
                answer=get_decline_response(lang_code, guardrails.decline_reason_code),
                is_declined=True, decline_reason=decline_reason,
                guardrails=guardrails, stage_timings=timings,
                total_latency_ms=round((time.perf_counter() - start_t) * 1000, 2),
                retrieval_latency_ms=retrieval_latency, generation_mode=actual_gen_mode,
            )

        # =============================================================
        # STAGE 9: TTS Voice Output (async, non-blocking)
        # =============================================================
        audio_b64 = None
        tts_ms = 0.0
        if request.enable_tts and config.TTS_ENABLED and _get_tts():
            tts_result = await self.harness.call_tool(
                "sarvam_tts_synthesis", answer=answer, lang_code=lang_code
            )
            tts_ms = tts_result.latency_ms
            if tts_result.ok and tts_result.data and tts_result.data.get("audio_base64"):
                audio_b64 = tts_result.data["audio_base64"]
                timings.append(StageTiming(
                    stage="sarvam_tts_synthesis", ms=tts_ms, success=True,
                    details=f"Sarvam {config.SARVAM_TTS_MODEL} | {config.SARVAM_TTS_SPEAKER} | {lang_code}"
                ))
            else:
                timings.append(StageTiming(
                    stage="sarvam_tts_synthesis", ms=tts_ms, success=False,
                    details=tts_result.error_message or "TTS unavailable (no audio returned)"
                ))

        # =============================================================
        # BUILD RESPONSE
        # =============================================================
        chunk_models = [
            RetrievedChunk(
                doc_id=h.get("doc_id", "doc_unknown"),
                lang=h.get("lang", lang_code),
                text=h.get("text", ""),
                dense_score=round(h.get("score", 0.0), 4),
                bm25_score=round(h.get("bm25_score", 0.0), 4),
                rrf_score=round(h.get("rrf_score", 0.0), 4),
                rerank_score=round(h.get("rerank_score", 0.0), 4),
                rank=h.get("final_rank", i + 1)
            ) for i, h in enumerate(fused_hits)
        ]

        total_latency = round((time.perf_counter() - start_t) * 1000, 2)

        response = QueryResponse(
            query=query_text,
            transcript=transcript,
            detected_language=lang_code,
            answer=answer,
            is_declined=False,
            top_chunks=chunk_models,
            guardrails=guardrails,
            stage_timings=timings,
            total_latency_ms=total_latency,
            retrieval_latency_ms=retrieval_latency,
            generation_mode=actual_gen_mode,
            llm_tokens_used=llm_tokens,
            audio_response_base64=audio_b64,
            tts_latency_ms=tts_ms,
        )

        # Telemetry
        metrics = get_metrics()
        metrics.observe_pipeline(total_latency)
        for st in timings:
            metrics.observe_stage(st.stage, st.ms)
        if guardrails.declined:
            metrics.record_rejection(guardrails.decline_reason_code or "DECLINED")

        if not bypass_cache:
            self.cache.store(query_vec, query_text, {
                "_response_data": {
                    "answer": answer,
                    "top_chunks": [c.model_dump() for c in chunk_models],
                    "guardrails": guardrails.model_dump(),
                    "generation_mode": actual_gen_mode,
                    "llm_tokens_used": llm_tokens,
                }
            }, lang=lang_code)

        return response

    async def synthesize_speech(self, text: str, lang_code: str) -> Optional[str]:
        """Async TTS for the UI's voice-after-answer pipeline.

        Returns base64 WAV audio, or None if TTS is disabled/unavailable.
        Decouples voice latency from answer latency: the UI calls this after the
        text answer has already rendered.
        """
        if not (config.TTS_ENABLED and _get_tts()):
            return None
        result = await self.harness.call_tool(
            "sarvam_tts_synthesis", answer=text, lang_code=lang_code
        )
        if result.ok and result.data and result.data.get("audio_base64"):
            return result.data["audio_base64"]
        return None


_ORCHESTRATOR = None

def get_orchestrator() -> RAGOrchestrator:
    global _ORCHESTRATOR
    if _ORCHESTRATOR is None:
        _ORCHESTRATOR = RAGOrchestrator()
    return _ORCHESTRATOR
