"""
Structured Pipeline Harness — Agent-like Tool Dispatch with Retries & Circuit Breakers.
Each pipeline stage is a registered 'tool' with typed I/O, retry policy, and timeout.
Provides structured error envelopes, fallback chains, and telemetry at every boundary.
"""

import asyncio
import functools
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


class CircuitBreaker:
    """
    Per-stage circuit breaker. Opens after `failure_threshold` consecutive failures.
    Auto-resets after `recovery_timeout` seconds.
    """
    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.consecutive_failures = 0
        self.last_failure_time: float = 0.0
        self.is_open = False

    def record_success(self):
        self.consecutive_failures = 0
        self.is_open = False

    def record_failure(self):
        self.consecutive_failures += 1
        self.last_failure_time = time.monotonic()
        if self.consecutive_failures >= self.failure_threshold:
            self.is_open = True

    def allow_request(self) -> bool:
        if not self.is_open:
            return True
        # Check if recovery timeout elapsed
        if (time.monotonic() - self.last_failure_time) >= self.recovery_timeout:
            self.is_open = False
            self.consecutive_failures = 0
            return True
        return False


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
    ):
        """Register a pipeline stage as a callable tool."""
        self._tools[name] = ToolSpec(
            name=name,
            fn=fn,
            max_retries=max_retries,
            timeout_ms=timeout_ms,
            is_async=is_async,
            circuit_breaker=CircuitBreaker(failure_threshold, recovery_timeout),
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
