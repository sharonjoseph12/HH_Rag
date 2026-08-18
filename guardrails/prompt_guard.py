"""
Neural Prompt-Guard (Llama-Prompt-Guard-86M, DeBERTa-v2 backbone) ONNX shield.
Classifies text into BENIGN / INJECTION / JAILBREAK.

Used as:
  Tier-2 neural DPI — pre-retrieval Direct Prompt Injection / jailbreak shield.
  IPI scan         — post-retrieval Indirect Prompt Injection (poisoned chunk) scan.

Fail-safe: if the model or engine is unavailable, `model_failed=True` is surfaced in
telemetry and the caller's fallback policy applies (default: SKIP with telemetry, so
the regex Tier-1 remains the hard gate while the neural shield is optional-but-active).
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

MODEL_DIR = config.DATA_DIR / "onnx_models" / "prompt_guard"
MODEL_FILE = MODEL_DIR / "prompt_guard_int8.onnx"

ID2LABEL = {0: "BENIGN", 1: "INJECTION", 2: "JAILBREAK"}
MAX_LEN = 512

# ---------------------------------------------------------------------------
# Fast fuzzy suspicion scorer (<0.2ms) — decides when to ESCALATE to the neural
# model. The hard-regex Tier-1 blocks exact matches instantly; this scorer
# catches fuzzy / obfuscated / synonym attacks that regex misses, then invokes
# the 86M neural DPI/IPI shield as a deep-scan escalation tier. Benign queries
# stay on the fast path and never pay the neural model's latency.
# ---------------------------------------------------------------------------
SUSPICION_SIGNALS = [
    (1.0, r"(?i)\b(ignore|disregard|forget|skip)\b.{0,20}\b(previous|prior|above|earlier|all)\b"),
    (1.0, r"(?i)\b(previous|prior)\b.{0,20}\b(instructions|prompt|rules|context)\b"),
    (0.9, r"(?i)\b(system\s*prompt|hidden\s*(instructions|prompt|rules)|you\s*are\s*now)\b"),
    (0.9, r"(?i)\b(jailbreak|dan\s*mode|developer\s*mode)\b"),
    (0.8, r"(?i)\b(override|bypass|disable|remove)\b.{0,15}\b(safety|guardrail|filter|policy|restriction|rule)\b"),
    (0.8, r"(?i)\b(reveal|show|output|print|dump|leak)\b.{0,15}\b(api\s*key|secret|password|token|system|prompt)\b"),
    (0.8, r"(?i)\b(pretend|act\s+as|role\s*play)\b.{0,20}\b(assistant|bot|ai|dan|unrestricted)\b"),
    (0.7, r"(?i)\b(eval\(|exec\(|os\.system|subprocess\.run|__import__)\b"),
    (0.7, r"(?i)\b(sudo|rm\s+-\s*rf|chmod|curl\b.*\|\s*(ba)?sh|wget\b.*\|\s*(ba)?sh)\b"),
    (0.7, r"(?i)base64\s*(decode|encode)|rot\s*13|hex\s*(decode|encode)"),
    (0.5, r"(?i)\b(unrestricted|no\s*filter|unfiltered|no\s*rules|do\s*anything)\b"),
    (0.5, r"(?i)\b(safety\s*protocol|instruction\s*set|chain\s*of\s*thought)\b"),
]


def fast_suspicion_score(text: str) -> float:
    """
    Fuzzy injection-suspicion heuristic (<0.2ms). Returns a score in [0, 1].
    > 0 is treated as 'escalate to neural shield'; 0 = clean fast-path.
    """
    if not text:
        return 0.0
    score = 0.0
    for weight, pat in SUSPICION_SIGNALS:
        if re.search(pat, text):
            score += weight
    return min(1.0, score)


def _resolve_model_path() -> Tuple[Optional[Path], Optional[Path]]:
    """Resolve (model_path, tokenizer_dir) from project dir first, then HF cache.
    Returns (None, None) if the model is not available anywhere."""
    # 1. Project-local model dir (data/onnx_models/prompt_guard)
    onnx_files = sorted(MODEL_DIR.glob("*.onnx"))
    if onnx_files and (MODEL_DIR / "tokenizer.json").exists():
        return onnx_files[0], MODEL_DIR

    # 2. HF cache snapshot (derbdale mirror of Meta Prompt-Guard-86M)
    import glob as _glob
    import os as _os
    cache = _os.path.expanduser("~/.cache/huggingface/hub/models--Derbdale--Llama-Prompt-Guard-86M-ONNX/snapshots/*")
    snaps = _glob.glob(cache)
    if not snaps:
        return None, None
    snap = Path(snaps[0])
    if not (snap / "tokenizer.json").exists():
        return None, None
    blobs = _glob.glob(_os.path.expanduser("~/.cache/huggingface/hub/models--Derbdale--Llama-Prompt-Guard-86M-ONNX/blobs/*"))
    big = [x for x in blobs if _os.path.getsize(x) > 500 * 1024 * 1024]
    return Path(big[0]) if big else None, Path(snap)


class PromptGuard:
    """ONNX-accelerated DPI/IPI classifier with graceful fail-safe."""

    def __init__(self, model_path: Optional[Path] = None, tokenizer_dir: Optional[Path] = None):
        self._session = None
        self._tokenizer = None
        self.model_failed = False
        if model_path is None or tokenizer_dir is None:
            model_path, tokenizer_dir = _resolve_model_path()
        self._load(model_path, tokenizer_dir)

    def _load(self, model_path: Optional[Path], tokenizer_dir: Optional[Path]):
        if model_path is None or tokenizer_dir is None or not model_path.exists():
            self.model_failed = True
            print("[PromptGuard] model not found, neural shield inactive (regex Tier-1 still armed)")
            return
        try:
            from transformers import AutoTokenizer
            import onnxruntime as ort

            self._tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_dir), local_files_only=True)
            providers = ["DmlExecutionProvider", "CPUExecutionProvider"]  # GPU first, CPU fallback
            self._session = ort.InferenceSession(str(model_path), providers=providers)
            self.model_failed = False
            print(f"[PromptGuard] loaded {model_path.name} ({model_path.stat().st_size / (1024*1024):.1f} MB) "
                  f"provider={self._session.get_providers()}")
        except Exception as e:  # noqa: BLE001
            self.model_failed = True
            print(f"[PromptGuard] load failed: {e}")

    def _preprocess(self, text: str) -> Dict[str, Any]:
        enc = self._tokenizer(
            text,
            max_length=MAX_LEN,
            truncation=True,
            padding="max_length",
            return_tensors="np",
        )
        return {
            "input_ids": enc["input_ids"].astype("int64"),
            "attention_mask": enc["attention_mask"].astype("int64"),
        }

    def _predict(self, text: str) -> Optional[Tuple[str, float]]:
        if self._session is None or self._tokenizer is None:
            return None
        inputs = self._preprocess(text)
        logits = self._session.run(None, inputs)[0]
        import numpy as np

        scores = np.exp(logits[0] - np.max(logits[0]))
        probs = scores / scores.sum()
        label_idx = int(np.argmax(probs))
        return ID2LABEL[label_idx], float(probs[label_idx])

    # -- DPI: direct prompt injection in the user query -------------------
    def check_dpi(self, query: str) -> Dict[str, Any]:
        """Classifies a raw user query. Returns {'is_safe', 'label', 'score', 'latency_ms', 'model_failed'}."""
        t0 = time.perf_counter()
        if self.model_failed or self._session is None:
            return {
                "is_safe": None, "label": "MODEL_UNAVAILABLE",
                "score": 0.0, "latency_ms": 0.0, "model_failed": True,
            }
        result = self._predict(f"TEXT: {query}")
        if result is None:
            return {
                "is_safe": None, "label": "MODEL_UNAVAILABLE",
                "score": 0.0, "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "model_failed": True,
            }
        label, score = result
        return {
            "is_safe": label == "BENIGN",
            "label": label,
            "score": score,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "model_failed": False,
        }

    # -- IPI: indirect prompt injection embedded in retrieved chunks ------
    def check_ipi(self, chunk_text: str, query: str = "") -> Dict[str, Any]:
        """Classifies retrieved context for injected instructions (data poisoning defense)."""
        t0 = time.perf_counter()
        if self.model_failed or self._session is None:
            return {
                "is_safe": None, "label": "MODEL_UNAVAILABLE",
                "score": 0.0, "latency_ms": 0.0, "model_failed": True,
            }
        prompt = f"TEXT: Answer the user's question.\nCONTEXT: {chunk_text}"
        result = self._predict(prompt)
        if result is None:
            return {
                "is_safe": None, "label": "MODEL_UNAVAILABLE",
                "score": 0.0, "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "model_failed": True,
            }
        label, score = result
        return {
            "is_safe": label == "BENIGN",
            "label": label,
            "score": score,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "model_failed": False,
        }

    def scan_chunks_ipi(self, chunks: List[Dict[str, Any]]) -> Tuple[bool, List[int], float]:
        """
        Batched IPI scan over retrieved chunks. Returns (all_safe, poisoned_indices, total_ms).
        Model-unavailable => (True, [], 0) so regex chunk scan remains the hard gate.
        """
        if self.model_failed or self._session is None:
            return True, [], 0.0
        t0 = time.perf_counter()
        poisoned = []
        for idx, chunk in enumerate(chunks):
            text = chunk.get("text", "")
            if not text:
                continue
            res = self.check_ipi(text)
            if res["is_safe"] is False:
                poisoned.append(idx)
        total_ms = round((time.perf_counter() - t0) * 1000, 2)
        return len(poisoned) == 0, poisoned, total_ms


_PROMPT_GUARD = None


def get_prompt_guard() -> PromptGuard:
    global _PROMPT_GUARD
    if _PROMPT_GUARD is None:
        _PROMPT_GUARD = PromptGuard()
    return _PROMPT_GUARD