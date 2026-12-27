"""Execution backends used by the task runner.

The local backend is intentionally small. The Docker backend provides a safer
boundary for untrusted task code by disabling network access and mounting only
the declared working directory.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol
import os
import shutil
import subprocess


@dataclass(slots=True)
class ExecutionResult:
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool = False


class Executor(Protocol):
    def run(self, command: str, *, cwd: str | None, env: Mapping[str, str], timeout_seconds: float) -> ExecutionResult:
        ...


class LocalExecutor:
    """Run a command in the host shell."""

    def run(self, command: str, *, cwd: str | None, env: Mapping[str, str], timeout_seconds: float) -> ExecutionResult:
        try:
            process = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                env=dict(env),
                text=True,
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
            return ExecutionResult(process.returncode, process.stdout, process.stderr)
        except subprocess.TimeoutExpired as exc:
            return ExecutionResult(None, _decode_output(exc.stdout), _decode_output(exc.stderr), timed_out=True)
        except OSError as exc:
            return ExecutionResult(None, "", str(exc))


class DockerExecutor:
    """Run a command in a network-disabled Docker container.

    The host working directory is mounted at `/workspace`. The container root
    filesystem is read-only and `/tmp` is a short-lived in-memory filesystem.
    This is a useful default boundary, though production deployments should
    still apply their own container policy and resource limits.
    """

    def __init__(self, image: str = "python:3.11-slim", docker_bin: str = "docker"):
        self.image = image
        self.docker_bin = docker_bin

    def build_command(self, command: str, *, cwd: str | None, env_keys: list[str]) -> list[str]:
        if not cwd:
            raise ValueError("DockerExecutor requires a task workdir")
        workdir = str(Path(cwd).expanduser().resolve())
        args = [
            self.docker_bin,
            "run",
            "--rm",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=256m",
            "--mount",
            f"type=bind,src={workdir},dst=/workspace",
            "--workdir",
            "/workspace",
        ]
        for key in env_keys:
            args.extend(["--env", key])
        args.extend([self.image, "/bin/sh", "-lc", command])
        return args

    def run(self, command: str, *, cwd: str | None, env: Mapping[str, str], timeout_seconds: float) -> ExecutionResult:
        if shutil.which(self.docker_bin) is None:
            raise FileNotFoundError(f"Docker executable not found: {self.docker_bin}")
        env_keys = [key for key in env if key not in os.environ or env[key] != os.environ.get(key)]
        args = self.build_command(command, cwd=cwd, env_keys=env_keys)
        child_env = os.environ.copy()
        child_env.update(env)
        try:
            process = subprocess.run(
                args,
                shell=False,
                cwd=cwd,
                env=child_env,
                text=True,
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
            return ExecutionResult(process.returncode, process.stdout, process.stderr)
        except subprocess.TimeoutExpired as exc:
            return ExecutionResult(None, _decode_output(exc.stdout), _decode_output(exc.stderr), timed_out=True)
        except OSError as exc:
            return ExecutionResult(None, "", str(exc))


def _decode_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else value
