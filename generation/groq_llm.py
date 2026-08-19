"""
Groq LLM Grounded Synthesis — Sub-500ms fluent answer generation.
Uses Llama 3.1 8B via Groq LPU for 500-1000 tok/s inference.
Answers are strictly grounded in retrieved context via system prompt engineering.
Falls back to TextRank extractive if Groq unavailable.
"""

import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

GROUNDING_SYSTEM_PROMPT = """You are a factual question-answering assistant. You MUST answer ONLY using the provided context passages.

RULES:
1. Answer ONLY from the provided context. Do NOT use any external knowledge.
2. If the context does not contain the answer, say "The provided context does not contain sufficient information to answer this question."
3. Keep answers concise — 2-3 sentences maximum.
4. Cite which passage the information comes from using [S1], [S2], etc.
5. Answer in the SAME LANGUAGE as the question. If the question is in Hindi, answer in Hindi. If in Marathi, answer in Marathi.
6. Do NOT hallucinate, speculate, or infer beyond what the passages explicitly state.
7. Do NOT add disclaimers, preambles, or meta-commentary."""

def build_grounded_prompt(query: str, retrieved_chunks: List[Dict[str, Any]], lang_code: str = "en") -> str:
    """Build a grounded prompt with numbered context passages (capped context budget)."""
    context_parts = []
    budget = 4000  # chars — keeps prompt fast while surfacing more evidence
    used = 0
    for i, chunk in enumerate(retrieved_chunks[:config.TOP_K_RETRIEVAL]):
        text = chunk.get("text", "").strip()
        if not text:
            continue
        if used + len(text) > budget:
            continue
        context_parts.append(f"[S{i+1}] {text}")
        used += len(text)

    context_block = "\n\n".join(context_parts)

    return f"""Context Passages:
{context_block}

Question ({lang_code.upper()}): {query}

Answer (use ONLY the context above, cite with [S1], [S2] etc):"""


class GroqLLMGenerator:
    """Groq-powered LLM synthesis with grounding enforcement."""

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or config.GROQ_API_KEY
        self.model = model or config.GROQ_MODEL
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from groq import Groq
                self._client = Groq(api_key=self.api_key)
            except ImportError:
                raise ImportError("groq package not installed. Run: pip install groq")
        return self._client

    def generate(
        self,
        query: str,
        retrieved_chunks: List[Dict[str, Any]],
        lang_code: str = "en",
        max_tokens: int = None,
        temperature: float = None,
    ) -> Dict[str, Any]:
        """
        Generate a grounded answer using Groq LLM.
        Returns dict with 'answer', 'model', 'tokens_used', 'latency_ms'.
        """
        if not self.api_key:
            return {
                "answer": "",
                "error": "GROQ_API_KEY not configured",
                "model": self.model,
                "tokens_used": 0,
                "latency_ms": 0.0,
            }

        user_prompt = build_grounded_prompt(query, retrieved_chunks, lang_code)
        max_tok = max_tokens or config.GROQ_MAX_TOKENS
        temp = temperature if temperature is not None else config.GROQ_TEMPERATURE

        t0 = time.perf_counter()
        try:
            client = self._get_client()
            completion = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": GROUNDING_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tok,
                temperature=temp,
                top_p=0.9,
                reasoning_effort=config.GROQ_REASONING_EFFORT,
                stream=False,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000
            answer = completion.choices[0].message.content.strip()
            usage = completion.usage

            return {
                "answer": answer,
                "model": self.model,
                "tokens_used": usage.total_tokens if usage else 0,
                "prompt_tokens": usage.prompt_tokens if usage else 0,
                "completion_tokens": usage.completion_tokens if usage else 0,
                "latency_ms": round(elapsed_ms, 2),
                "error": None,
            }

        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            return {
                "answer": "",
                "error": f"{type(e).__name__}: {str(e)}",
                "model": self.model,
                "tokens_used": 0,
                "latency_ms": round(elapsed_ms, 2),
            }


_LLM_GENERATOR = None

def get_llm_generator() -> GroqLLMGenerator:
    global _LLM_GENERATOR
    if _LLM_GENERATOR is None:
        _LLM_GENERATOR = GroqLLMGenerator()
    return _LLM_GENERATOR
