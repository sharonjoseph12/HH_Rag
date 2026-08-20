"""
Lightweight Prometheus-format metrics (no external deps).

Exposes real-time histograms/counters for the /metrics endpoint:
  - rag_pipeline_latency_seconds            (total request latency, bucketized)
  - rag_stage_latency_seconds{stage=...}    (per-pipeline-stage)
  - rag_guardrail_rejections_total{reason=...}
  - rag_cache_hit_ratio
  - rag_circuit_breaker{service=...}        (0=CLOSED, 1=HALF_OPEN, 2=OPEN)
Thread-safe via a lock; the event loop is the only writer in practice.
"""

import threading
import time
from collections import Counter
from typing import Dict, List


class Histogram:
    __slots__ = ("name", "help", "buckets", "counts", "sum", "count")

    def __init__(self, name: str, help_: str, buckets: List[float]):
        self.name = name
        self.help = help_
        self.buckets = sorted(buckets)
        self.counts = [0] * (len(self.buckets) + 1)
        self.sum = 0.0
        self.count = 0

    def observe(self, value: float) -> None:
        self.sum += value
        self.count += 1
        for i, b in enumerate(self.buckets):
            if value <= b:
                self.counts[i] += 1
        self.counts[-1] += 1  # +Inf

    def render(self, labels: str = "") -> str:
        lines = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} histogram"]
        for i, b in enumerate(self.buckets):
            le = str(b)
            lines.append(f"{self.name}_bucket{{le=\"{le}\"{labels}}} {self.counts[i]}")
        lines.append(f"{self.name}_bucket{{le=\"+Inf\"{labels}}} {self.counts[-1]}")
        lines.append(f"{self.name}_sum{labels} {self.sum:.4f}")
        lines.append(f"{self.name}_count{labels} {self.count}")
        return "\n".join(lines)


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.pipeline_latency = Histogram(
            "rag_pipeline_latency_seconds",
            "End-to-end RAG request latency (post-STT, pre-TTS).",
            [0.01, 0.025, 0.05, 0.07, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
        )
        self._stage_hist: Dict[str, Histogram] = {}
        self.rejections: Counter = Counter()
        self.cache_hits = 0
        self.cache_misses = 0
        self._circuit: Dict[str, str] = {}

    def observe_pipeline(self, ms: float) -> None:
        with self._lock:
            self.pipeline_latency.observe(ms / 1000.0)

    def observe_stage(self, stage: str, ms: float) -> None:
        with self._lock:
            h = self._stage_hist.get(stage)
            if h is None:
                h = Histogram(f"rag_stage_latency_seconds",
                              "Per-pipeline-stage latency.",
                              [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0])
                self._stage_hist[stage] = h
            h.observe(ms / 1000.0)

    def record_rejection(self, reason: str) -> None:
        with self._lock:
            self.rejections[reason or "UNKNOWN"] += 1

    def record_cache(self, hit: bool) -> None:
        with self._lock:
            if hit:
                self.cache_hits += 1
            else:
                self.cache_misses += 1

    def set_circuit(self, service: str, state: str) -> None:
        with self._lock:
            self._circuit[service] = state

    def render(self) -> str:
        with self._lock:
            parts = [self.pipeline_latency.render()]
            for stage, h in sorted(self._stage_hist.items()):
                parts.append(h.render(labels=f",stage=\"{stage}\""))
            parts.append("# HELP rag_guardrail_rejections_total Guardrail declines by reason code.")
            parts.append("# TYPE rag_guardrail_rejections_total counter")
            for reason, n in sorted(self.rejections.items()):
                parts.append(f"rag_guardrail_rejections_total{{reason=\"{reason}\"}} {n}")
            total = self.cache_hits + self.cache_misses
            ratio = (self.cache_hits / total) if total else 0.0
            parts.append("# HELP rag_cache_hit_ratio Semantic-cache hit ratio.")
            parts.append("# TYPE rag_cache_hit_ratio gauge")
            parts.append(f"rag_cache_hit_ratio {ratio:.4f}")
            parts.append("# HELP rag_circuit_breaker Circuit state per external service (0=CLOSED 1=HALF_OPEN 2=OPEN).")
            parts.append("# TYPE rag_circuit_breaker gauge")
            state_num = {"CLOSED": 0, "HALF_OPEN": 1, "OPEN": 2}
            for service, state in sorted(self._circuit.items()):
                parts.append(f"rag_circuit_breaker{{service=\"{service}\"}} {state_num.get(state, 0)}")
            return "\n".join(parts) + "\n"


_METRICS = None


def get_metrics() -> Metrics:
    global _METRICS
    if _METRICS is None:
        _METRICS = Metrics()
    return _METRICS