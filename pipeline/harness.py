"""
Structured Pipeline Harness — Agent-like Tool Dispatch with Retries & Circuit Breakers.
Each pipeline stage is a registered 'tool' with typed I/O, retry policy, and timeout.
Provides structured error envelopes, fallback chains, and telemetry at every boundary.
"""

import asyncio
import functools
import random
import time
import traceback
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union


class StageStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    TIMEOUT = "TIMEOUT"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    RETRIED = "RETRIED"


@dataclass
class StageResult:
    """Typed envelope wrapping every pipeline stage output."""
    stage_name: str
    status: StageStatus
    data: Any = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    latency_ms: float = 0.0
    retry_count: int = 0
    attempt_latencies: List[float] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == StageStatus.SUCCESS


class CircuitState(str, Enum):
    """Three-state circuit breaker state machine."""
    CLOSED = "CLOSED"          # normal operation; failures counted
    OPEN = "OPEN"              # fail-fast; no calls allowed until backoff elapses
    HALF_OPEN = "HALF_OPEN"    # probe period after backoff; one success closes


class CircuitBreaker:
    """
    Stateful per-stage circuit breaker (CLOSED -> OPEN -> HALF_OPEN -> CLOSED).

    - Opens after `failure_threshold` consecutive failures.
    - While OPEN, requests fail fast (CIRCUIT_OPEN) so a down external service
      can't stall the pipeline.
    - After a jittered exponential backoff, a HALF_OPEN probe is allowed;
      success closes the circuit, failure reopens it with doubled backoff.
    """
    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 30.0,
                 max_timeout: float = 300.0, jitter: float = 0.2):
        self.failure_threshold = failure_threshold
        self.base_timeout = recovery_timeout
        self.max_timeout = max_timeout
        self.jitter = jitter
        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0
        self._backoff = float(recovery_timeout)
        self._opened_at: float = 0.0

    def _next_backoff(self) -> float:
        doubled = min(self._backoff * 2 * (1.0 + self.jitter), self.max_timeout)
        return max(self.base_timeout, doubled)

    def allow_request(self) -> bool:
        now = time.monotonic()
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if (now - self._opened_at) >= self._backoff:
                # Probe the service with a trial request.
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        # HALF_OPEN: allow the probe(s) through.
        return True

    def record_success(self):
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            self._backoff = float(self.base_timeout)
        self.consecutive_failures = 0

    def record_failure(self):
        self.consecutive_failures += 1
        now = time.monotonic()
        if self.state == CircuitState.HALF_OPEN:
            # Probe failed -> reopen with doubled jittered backoff.
            self.state = CircuitState.OPEN
            self._opened_at = now
            self._backoff = self._next_backoff()
        elif self.consecutive_failures >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self._opened_at = now
            self._backoff = float(self.base_timeout)

    @property
    def is_open(self) -> bool:
        return self.state == CircuitState.OPEN

    def telemetry(self) -> Dict[str, Any]:
        return {
            "state": self.state.value,
            "consecutive_failures": self.consecutive_failures,
            "backoff_s": round(self._backoff, 1),
        }


@dataclass
class ToolSpec:
    """Registry entry for a pipeline stage tool."""
    name: str
    fn: Callable
    max_retries: int = 1
    timeout_ms: float = 5000.0
    is_async: bool = False
    circuit_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    fallback_fn: Optional[Callable] = None


class PipelineHarness:
    """
    Orchestrates pipeline stages as discrete tool calls with:
    - Typed input/output (StageResult envelopes)
    - Configurable retry with exponential backoff
    - Per-stage circuit breakers
    - Timeout enforcement
    - Fallback chains
    - Full telemetry capture
    """

    def __init__(self):
        self._tools: Dict[str, ToolSpec] = {}

    def register_tool(
        self,
        name: str,
        fn: Callable,
        max_retries: int = 1,
        timeout_ms: float = 5000.0,
        is_async: bool = False,
        fallback_fn: Optional[Callable] = None,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        max_circuit_timeout: float = 300.0,
        circuit_jitter: float = 0.2,
    ):
        """Register a pipeline stage as a callable tool."""
        self._tools[name] = ToolSpec(
            name=name,
            fn=fn,
            max_retries=max_retries,
            timeout_ms=timeout_ms,
            is_async=is_async,
            circuit_breaker=CircuitBreaker(failure_threshold, recovery_timeout,
                                           max_circuit_timeout, circuit_jitter),
            fallback_fn=fallback_fn,
        )

    async def call_tool(self, name: str, **kwargs) -> StageResult:
        """
        Execute a registered tool with retry, timeout, and circuit breaker enforcement.
        Returns a StageResult envelope regardless of outcome.
        """
        spec = self._tools.get(name)
        if spec is None:
            return StageResult(
                stage_name=name,
                status=StageStatus.FAILED,
                error_code="TOOL_NOT_FOUND",
                error_message=f"No tool registered with name '{name}'",
            )

        # Circuit breaker check
        if not spec.circuit_breaker.allow_request():
            return StageResult(
                stage_name=name,
                status=StageStatus.CIRCUIT_OPEN,
                error_code="CIRCUIT_OPEN",
                error_message=f"Circuit breaker open for '{name}' after repeated failures",
            )

        attempt_latencies = []
        last_error = None

        try:
            from pipeline.metrics import get_metrics
            _publish = lambda: get_metrics().set_circuit(name, spec.circuit_breaker.telemetry()["state"])
        except Exception:  # noqa: BLE001
            _publish = lambda: None

        for attempt in range(spec.max_retries + 1):
            t0 = time.perf_counter()
            try:
                timeout_s = spec.timeout_ms / 1000.0

                if spec.is_async:
                    result = await asyncio.wait_for(spec.fn(**kwargs), timeout=timeout_s)
                else:
                    result = await asyncio.wait_for(
                        asyncio.to_thread(spec.fn, **kwargs),
                        timeout=timeout_s,
                    )

                elapsed_ms = (time.perf_counter() - t0) * 1000
                attempt_latencies.append(round(elapsed_ms, 2))
                spec.circuit_breaker.record_success()
                _publish()

                return StageResult(
                    stage_name=name,
                    status=StageStatus.RETRIED if attempt > 0 else StageStatus.SUCCESS,
                    data=result,
                    latency_ms=round(elapsed_ms, 2),
                    retry_count=attempt,
                    attempt_latencies=attempt_latencies,
                )

            except asyncio.TimeoutError:
                elapsed_ms = (time.perf_counter() - t0) * 1000
                attempt_latencies.append(round(elapsed_ms, 2))
                last_error = f"Timeout after {spec.timeout_ms}ms"
                spec.circuit_breaker.record_failure()

            except Exception as e:
                elapsed_ms = (time.perf_counter() - t0) * 1000
                attempt_latencies.append(round(elapsed_ms, 2))
                last_error = f"{type(e).__name__}: {str(e)}"
                spec.circuit_breaker.record_failure()

            # Exponential backoff between retries
            if attempt < spec.max_retries:
                await asyncio.sleep(0.05 * (2 ** attempt))

        # All retries exhausted — try fallback
        if spec.fallback_fn is not None:
            t0 = time.perf_counter()
            try:
                if asyncio.iscoroutinefunction(spec.fallback_fn):
                    result = await spec.fallback_fn(**kwargs)
                else:
                    result = await asyncio.to_thread(spec.fallback_fn, **kwargs)

                elapsed_ms = (time.perf_counter() - t0) * 1000
                return StageResult(
                    stage_name=name,
                    status=StageStatus.RETRIED,
                    data=result,
                    latency_ms=round(elapsed_ms, 2),
                    retry_count=spec.max_retries + 1,
                    attempt_latencies=attempt_latencies,
                )
            except Exception:
                pass

        total_ms = sum(attempt_latencies) if attempt_latencies else 0.0
        _publish()
        return StageResult(
            stage_name=name,
            status=StageStatus.TIMEOUT if "Timeout" in (last_error or "") else StageStatus.FAILED,
            error_code="STAGE_FAILED",
            error_message=last_error,
            latency_ms=round(total_ms, 2),
            retry_count=spec.max_retries,
            attempt_latencies=attempt_latencies,
        )

    def get_tool_names(self) -> List[str]:
        return list(self._tools.keys())

    def circuit_telemetry(self) -> Dict[str, Any]:
        """Expose per-tool circuit-breaker state for /health and /metrics."""
        return {
            name: spec.circuit_breaker.telemetry()
            for name, spec in self._tools.items()
        }
