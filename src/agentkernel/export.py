"""Portable trace and bundle export."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import hashlib
import json
import zipfile

from .store import RunStore


TRACE_SCHEMA = "agentkernel.trace/v0.1"


def trace_dict(store: RunStore, run_id: str) -> dict[str, Any]:
    run = store.get_run(run_id)
    checkpoints = store.get_checkpoints(run_id)
    events = store.get_events(run_id)
    return {
        "schema": TRACE_SCHEMA,
        "run": {key: run[key] for key in run.keys()},
        "checkpoints": [{key: row[key] for key in row.keys()} for row in checkpoints],
        "events": [
            {
                "sequence": row["sequence"],
                "event_type": row["event_type"],
                "step_index": row["step_index"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            }
            for row in events
        ],
    }


def write_trace(store: RunStore, run_id: str, destination: str | Path) -> Path:
    path = Path(destination).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(trace_dict(store, run_id), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_bundle(store: RunStore, run_id: str, destination: str | Path) -> Path:
    path = Path(destination).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    trace = json.dumps(trace_dict(store, run_id), ensure_ascii=False, indent=2) + "\n"
    run = store.get_run(run_id)
    summary = (
        f"# AgentKernel bundle\n\n"
        f"- Run: `{run_id}`\n"
        f"- Task: `{run['task_name']}`\n"
        f"- Status: `{run['status']}`\n"
        f"- Trace schema: `{TRACE_SCHEMA}`\n\n"
        "This bundle contains redacted run metadata, checkpoints, and events. "
        "It does not contain live credentials or a copy of the execution environment.\n"
    )
    files = {"trace.json": trace.encode("utf-8"), "README.md": summary.encode("utf-8")}
    manifest_lines = []
    for name, content in files.items():
        manifest_lines.append(f"{hashlib.sha256(content).hexdigest()}  {name}")
    files["MANIFEST.sha256"] = ("\n".join(manifest_lines) + "\n").encode("utf-8")
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path
