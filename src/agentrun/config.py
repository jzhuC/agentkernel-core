"""Task file loading with JSON and YAML support."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

from .models import TaskSpec


def load_task(path: str | Path) -> TaskSpec:
    task_path = Path(path).expanduser().resolve()
    if not task_path.exists():
        raise FileNotFoundError(task_path)
    text = task_path.read_text(encoding="utf-8")
    try:
        raw: Any = json.loads(text)
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError as exc:
            raise ValueError("task is not JSON and PyYAML is not installed") from exc
        raw = yaml.safe_load(text)
    if not isinstance(raw, dict):
        raise ValueError("task file must contain a mapping/object")
    task = TaskSpec.from_mapping(raw)
    if task.workdir:
        workdir = Path(task.workdir)
        if not workdir.is_absolute():
            task.workdir = str((task_path.parent / workdir).resolve())
    else:
        task.workdir = str(task_path.parent)
    return task
