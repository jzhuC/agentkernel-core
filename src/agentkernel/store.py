"""Append-only SQLite storage for runs, events, outputs, and checkpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json
import sqlite3
import uuid

from .models import RunSummary, TaskSpec, utc_now
from .security import redact_text, redact_value


SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY,
  task_name TEXT NOT NULL,
  task_json TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  current_step INTEGER NOT NULL DEFAULT 0,
  total_steps INTEGER NOT NULL,
  parent_run_id TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL REFERENCES runs(run_id),
  sequence INTEGER NOT NULL,
  event_type TEXT NOT NULL,
  step_index INTEGER,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(run_id, sequence)
);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id, sequence);
CREATE TABLE IF NOT EXISTS checkpoints (
  run_id TEXT NOT NULL REFERENCES runs(run_id),
  step_index INTEGER NOT NULL,
  step_name TEXT NOT NULL,
  status TEXT NOT NULL,
  exit_code INTEGER,
  stdout TEXT NOT NULL DEFAULT '',
  stderr TEXT NOT NULL DEFAULT '',
  started_at TEXT NOT NULL,
  finished_at TEXT,
  output_hash TEXT,
  PRIMARY KEY(run_id, step_index)
);
"""


class RunStore:
    def __init__(self, database: str | Path):
        self.database = str(Path(database).expanduser().resolve())
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.database)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "RunStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def create_run(self, task: TaskSpec, parent_run_id: str | None = None) -> str:
        run_id = uuid.uuid4().hex[:12]
        now = utc_now()
        self._conn.execute(
            "INSERT INTO runs(run_id, task_name, task_json, status, started_at, total_steps, parent_run_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, task.name, json.dumps(_task_to_json(task), ensure_ascii=False), "running", now, len(task.steps), parent_run_id, now),
        )
        self._conn.commit()
        self.append_event(run_id, "run_started", None, {"task_name": task.name, "parent_run_id": parent_run_id})
        return run_id

    def append_event(self, run_id: str, event_type: str, step_index: int | None, payload: dict[str, Any]) -> None:
        payload = redact_value(payload)
        row = self._conn.execute("SELECT COALESCE(MAX(sequence), -1) + 1 AS next_sequence FROM events WHERE run_id = ?", (run_id,)).fetchone()
        self._conn.execute(
            "INSERT INTO events(run_id, sequence, event_type, step_index, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, int(row["next_sequence"]), event_type, step_index, json.dumps(payload, ensure_ascii=False, default=str), utc_now()),
        )
        self._conn.commit()

    def start_step(self, run_id: str, step_index: int, step_name: str) -> None:
        now = utc_now()
        self._conn.execute(
            "INSERT INTO checkpoints(run_id, step_index, step_name, status, started_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(run_id, step_index) DO UPDATE SET step_name=excluded.step_name, status=excluded.status, started_at=excluded.started_at, finished_at=NULL, exit_code=NULL, stdout='', stderr='', output_hash=NULL",
            (run_id, step_index, step_name, "running", now),
        )
        self._conn.execute("UPDATE runs SET current_step = ?, status = 'running' WHERE run_id = ?", (step_index, run_id))
        self._conn.commit()
        self.append_event(run_id, "step_started", step_index, {"step_name": step_name})

    def finish_step(self, run_id: str, step_index: int, *, status: str, exit_code: int | None, stdout: str, stderr: str, output_hash: str) -> None:
        finished = utc_now()
        stdout = redact_text(stdout)
        stderr = redact_text(stderr)
        self._conn.execute(
            "UPDATE checkpoints SET status=?, exit_code=?, stdout=?, stderr=?, finished_at=?, output_hash=? WHERE run_id=? AND step_index=?",
            (status, exit_code, stdout, stderr, finished, output_hash, run_id, step_index),
        )
        self._conn.commit()
        self.append_event(run_id, "step_finished", step_index, {"status": status, "exit_code": exit_code, "output_hash": output_hash})

    def finish_run(self, run_id: str, status: str) -> None:
        self._conn.execute("UPDATE runs SET status=?, finished_at=? WHERE run_id=?", (status, utc_now(), run_id))
        self._conn.commit()
        self.append_event(run_id, "run_finished", None, {"status": status})

    def get_run(self, run_id: str) -> sqlite3.Row:
        row = self._conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown run {run_id}")
        return row

    def get_checkpoints(self, run_id: str) -> list[sqlite3.Row]:
        return list(self._conn.execute("SELECT * FROM checkpoints WHERE run_id=? ORDER BY step_index", (run_id,)))

    def get_events(self, run_id: str) -> list[sqlite3.Row]:
        return list(self._conn.execute("SELECT * FROM events WHERE run_id=? ORDER BY sequence", (run_id,)))

    def list_runs(self, limit: int = 20) -> list[RunSummary]:
        rows = self._conn.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [
            RunSummary(row["run_id"], row["task_name"], row["status"], row["started_at"], row["finished_at"], row["current_step"], row["total_steps"], self.database)
            for row in rows
        ]

    def task_for_run(self, run_id: str) -> TaskSpec:
        row = self.get_run(run_id)
        return _task_from_json(json.loads(row["task_json"]))

    def validate_task_for_run(self, run_id: str, task: TaskSpec) -> None:
        row = self.get_run(run_id)
        recorded = _task_from_json(json.loads(row["task_json"]))
        if task.name != recorded.name:
            raise ValueError(f"task name mismatch for run {run_id}: expected {recorded.name!r}, got {task.name!r}")
        if len(task.steps) != len(recorded.steps):
            raise ValueError(f"step count mismatch for run {run_id}: expected {len(recorded.steps)}, got {len(task.steps)}")
        expected_names = [step.name for step in recorded.steps]
        actual_names = [step.name for step in task.steps]
        if actual_names != expected_names:
            raise ValueError(f"step names mismatch for run {run_id}: expected {expected_names!r}, got {actual_names!r}")


def _task_to_json(task: TaskSpec) -> dict[str, Any]:
    return redact_value({
        "name": task.name,
        "workdir": task.workdir,
        "metadata": task.metadata,
        "steps": [
            {
                "name": step.name,
                "command": step.command,
                "timeout_seconds": step.timeout_seconds,
                "env": step.env,
                "continue_on_error": step.continue_on_error,
                "max_output_chars": step.max_output_chars,
            }
            for step in task.steps
        ],
    })


def _task_from_json(raw: dict[str, Any]) -> TaskSpec:
    return TaskSpec.from_mapping(raw)
