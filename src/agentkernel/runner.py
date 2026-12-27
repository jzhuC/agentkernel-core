"""Sequential task execution with durable checkpoints and resumability."""

from __future__ import annotations

from typing import Callable
import os
import subprocess
import time

from .models import StepSpec, TaskSpec, sha256_text
from .security import redact_text
from .store import RunStore


OutputCallback = Callable[[str], None]


class TaskRunner:
    def __init__(self, store: RunStore, *, output: OutputCallback | None = print):
        self.store = store
        self.output = output

    def run(self, task: TaskSpec, *, run_id: str | None = None, parent_run_id: str | None = None, from_step: int = 0) -> str:
        if run_id is None:
            run_id = self.store.create_run(task, parent_run_id=parent_run_id)
        else:
            self.store.validate_task_for_run(run_id, task)
        completed = {row["step_index"] for row in self.store.get_checkpoints(run_id) if row["status"] == "succeeded"}
        if self.output:
            self.output(f"run {run_id} started with {len(task.steps)} step(s)")
        try:
            for index, step in enumerate(task.steps):
                if index < from_step or index in completed:
                    continue
                result = self._run_step(run_id, task, index, step)
                if result != "succeeded" and not step.continue_on_error:
                    self.store.finish_run(run_id, "failed")
                    if self.output:
                        self.output(f"run {run_id} failed at step {index + 1}: {step.name}")
                    return run_id
            self.store.finish_run(run_id, "succeeded")
            if self.output:
                self.output(f"run {run_id} completed successfully")
            return run_id
        except KeyboardInterrupt:
            self.store.finish_run(run_id, "interrupted")
            if self.output:
                self.output(f"run {run_id} interrupted; resume with `agentkernel resume {run_id}`")
            raise
        except Exception:
            self.store.finish_run(run_id, "failed")
            raise

    def _run_step(self, run_id: str, task: TaskSpec, index: int, step: StepSpec) -> str:
        self.store.start_step(run_id, index, step.name)
        if self.output:
            self.output(f"[{index + 1}/{len(task.steps)}] {step.name}: {step.command}")
        env = os.environ.copy()
        env.update(step.env)
        started = time.monotonic()
        stdout = ""
        stderr = ""
        exit_code: int | None = None
        status = "failed"
        try:
            process = subprocess.run(
                step.command,
                shell=True,
                cwd=task.workdir,
                env=env,
                text=True,
                capture_output=True,
                timeout=step.timeout_seconds,
                check=False,
            )
            stdout = process.stdout
            stderr = process.stderr
            exit_code = process.returncode
            status = "succeeded" if exit_code == 0 else "failed"
        except subprocess.TimeoutExpired as exc:
            stdout = _decode_output(exc.stdout)
            stderr = _decode_output(exc.stderr) + f"\nTimed out after {step.timeout_seconds:.1f}s"
            status = "timed_out"
        except OSError as exc:
            stderr = str(exc)
            status = "failed"
        stdout = redact_text(stdout)
        stderr = redact_text(stderr)
        stdout = _truncate(stdout, step.max_output_chars)
        stderr = _truncate(stderr, step.max_output_chars)
        output_hash = sha256_text(stdout + "\0" + stderr)
        self.store.finish_step(run_id, index, status=status, exit_code=exit_code, stdout=stdout, stderr=stderr, output_hash=output_hash)
        if self.output:
            elapsed = time.monotonic() - started
            self.output(f"    {status} in {elapsed:.2f}s, output={output_hash[:12]}")
            if stdout.strip():
                self.output(_indent(stdout.rstrip()))
            if stderr.strip():
                self.output(_indent(stderr.rstrip()))
        return status


def _decode_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else value


def _indent(text: str) -> str:
    return "\n".join(f"    | {line}" for line in text.splitlines())


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    omitted = len(text) - limit
    return text[:limit] + f"\n[AgentKernel truncated {omitted} characters]"
