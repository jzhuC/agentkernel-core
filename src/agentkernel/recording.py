"""Framework-neutral event recording API."""

from __future__ import annotations

from typing import Any

from .security import redact_value
from .store import RunStore


class RunRecorder:
    """Record structured Agent activity into an existing AgentKernel run.

    Framework integrations can use this class without depending on the task
    runner. Payloads are redacted by the storage layer before persistence.
    """

    def __init__(self, store: RunStore, run_id: str):
        store.get_run(run_id)
        self.store = store
        self.run_id = run_id

    def record(self, event_type: str, payload: dict[str, Any] | None = None, *, step_index: int | None = None) -> None:
        if not event_type or any(char.isspace() for char in event_type):
            raise ValueError("event_type must be a non-empty token without whitespace")
        self.store.append_event(self.run_id, event_type, step_index, redact_value(payload or {}))

    def model_call(self, *, provider: str, model: str, input_tokens: int | None = None, output_tokens: int | None = None, latency_ms: float | None = None, **extra: Any) -> None:
        self.record("model_call", {"provider": provider, "model": model, "input_tokens": input_tokens, "output_tokens": output_tokens, "latency_ms": latency_ms, **extra})

    def tool_call(self, *, tool: str, status: str, latency_ms: float | None = None, **extra: Any) -> None:
        self.record("tool_call", {"tool": tool, "status": status, "latency_ms": latency_ms, **extra})

    def memory_event(self, *, operation: str, namespace: str | None = None, **extra: Any) -> None:
        self.record("memory_event", {"operation": operation, "namespace": namespace, **extra})
