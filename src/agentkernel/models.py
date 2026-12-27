"""Data structures shared by the runner and the SQLite event store."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
import hashlib
import json


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class StepSpec:
    name: str
    command: str
    timeout_seconds: float = 300.0
    env: dict[str, str] = field(default_factory=dict)
    continue_on_error: bool = False
    max_output_chars: int = 100_000

    @classmethod
    def from_mapping(cls, raw: dict[str, Any], index: int) -> "StepSpec":
        if "command" not in raw:
            raise ValueError(f"step {index} is missing 'command'")
        name = str(raw.get("name") or f"step-{index + 1}")
        timeout = float(raw.get("timeout_seconds", 300.0))
        if timeout <= 0:
            raise ValueError(f"step {name!r} timeout_seconds must be positive")
        env = {str(k): str(v) for k, v in dict(raw.get("env", {})).items()}
        max_output_chars = int(raw.get("max_output_chars", 100_000))
        if max_output_chars < 1_000:
            raise ValueError(f"step {name!r} max_output_chars must be at least 1000")
        command_raw = raw["command"]
        # YAML 1.1 parses bare `true` and `false` as booleans. Commands are
        # shell strings, so preserve the intuitive command spelling here.
        if isinstance(command_raw, bool):
            command = "true" if command_raw else "false"
        else:
            command = str(command_raw)
        return cls(
            name=name,
            command=command,
            timeout_seconds=timeout,
            env=env,
            continue_on_error=bool(raw.get("continue_on_error", False)),
            max_output_chars=max_output_chars,
        )


@dataclass(slots=True)
class TaskSpec:
    name: str
    steps: list[StepSpec]
    workdir: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, raw: dict[str, Any]) -> "TaskSpec":
        raw_steps = raw.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError("task must contain a non-empty 'steps' list")
        return cls(
            name=str(raw.get("name") or "agentkernel-task"),
            steps=[StepSpec.from_mapping(step, i) for i, step in enumerate(raw_steps)],
            workdir=str(raw["workdir"]) if raw.get("workdir") else None,
            metadata=dict(raw.get("metadata", {})),
        )


@dataclass(slots=True)
class RunSummary:
    run_id: str
    task_name: str
    status: str
    started_at: str
    finished_at: str | None
    current_step: int
    total_steps: int
    database: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
