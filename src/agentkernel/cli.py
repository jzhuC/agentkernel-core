"""Command line interface for AgentKernel."""

from __future__ import annotations

from pathlib import Path
import argparse
import json
import sys

from . import __version__
from .config import load_task
from .execution import DockerExecutor, LocalExecutor
from .export import write_bundle, write_trace
from .runner import TaskRunner
from .server import serve
from .store import RunStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentkernel", description="Run long tasks with checkpoints and offline replay.")
    parser.add_argument("--version", action="version", version=f"agentkernel {__version__}")
    parser.add_argument("--db", default=".agentkernel/runs.db", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run a task file")
    run.add_argument("task_file")
    run.add_argument("--from-step", type=int, default=0, help="start at a zero-based step index")
    run.add_argument("--executor", choices=["local", "docker"], default="local")
    run.add_argument("--docker-image", default="python:3.11-slim")

    resume = sub.add_parser("resume", help="resume an interrupted or failed run")
    resume.add_argument("run_id")
    resume.add_argument("--task-file", help="original task file, useful when commands contain redacted secrets")
    resume.add_argument("--from-step", type=int, default=0, help="force a step index to rerun")
    resume.add_argument("--executor", choices=["local", "docker"], default="local")
    resume.add_argument("--docker-image", default="python:3.11-slim")

    sub.add_parser("list", help="list recent runs").add_argument("--limit", type=int, default=20)
    inspect = sub.add_parser("inspect", help="inspect checkpoints and outputs")
    inspect.add_argument("run_id")
    replay = sub.add_parser("replay", help="replay a recorded run without executing commands")
    replay.add_argument("run_id")
    export = sub.add_parser("export", help="export a portable JSON trace")
    export.add_argument("run_id")
    export.add_argument("--out", required=True, help="destination JSON file")
    bundle = sub.add_parser("bundle", help="export a portable ZIP bundle")
    bundle.add_argument("run_id")
    bundle.add_argument("--out", required=True, help="destination ZIP file")
    init = sub.add_parser("init", help="create a starter task file")
    init.add_argument("path", nargs="?", default="task.yaml")
    init.add_argument("--force", action="store_true", help="overwrite an existing file")
    demo = sub.add_parser("demo", help="create and run a self-contained demo task")
    demo.add_argument("--keep", action="store_true", help="keep the generated task file")
    serve_parser = sub.add_parser("serve", help="serve a local run timeline")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8787)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _dispatch(args)
    except KeyboardInterrupt:
        print("agentkernel: interrupted", file=sys.stderr)
        return 130
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"agentkernel: error: {exc}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "init":
        return _init_task(args.path, force=args.force)
    if args.command == "serve":
        serve(args.db, args.host, args.port)
        return 0
    with RunStore(args.db) as store:
        if args.command == "run":
            task = load_task(args.task_file)
            run_id = TaskRunner(store, executor=_executor(args.executor, args.docker_image)).run(task, from_step=args.from_step)
            return _exit_code(store, run_id)
        if args.command == "resume":
            task = load_task(args.task_file) if args.task_file else store.task_for_run(args.run_id)
            run_id = TaskRunner(store, executor=_executor(args.executor, args.docker_image)).run(task, run_id=args.run_id, from_step=args.from_step)
            return _exit_code(store, run_id)
        if args.command == "list":
            for item in store.list_runs(args.limit):
                print(f"{item.run_id}\t{item.status:11}\t{item.task_name}\tstep {item.current_step + 1}/{item.total_steps}\t{item.started_at}")
            return 0
        if args.command == "inspect":
            _inspect(store, args.run_id)
            return 0
        if args.command == "replay":
            _replay(store, args.run_id)
            return 0
        if args.command == "export":
            path = write_trace(store, args.run_id, args.out)
            print(path)
            return 0
        if args.command == "bundle":
            path = write_bundle(store, args.run_id, args.out)
            print(path)
            return 0
        if args.command == "demo":
            return _demo(store, keep=args.keep)
    return 1


def _executor(name: str, image: str):
    return DockerExecutor(image=image) if name == "docker" else LocalExecutor()


def _exit_code(store: RunStore, run_id: str) -> int:
    return 0 if store.get_run(run_id)["status"] == "succeeded" else 1


def _inspect(store: RunStore, run_id: str) -> None:
    row = store.get_run(run_id)
    print(json.dumps({key: row[key] for key in row.keys()}, ensure_ascii=False, indent=2))
    for checkpoint in store.get_checkpoints(run_id):
        print(f"\nstep {checkpoint['step_index'] + 1}: {checkpoint['step_name']} [{checkpoint['status']}]")
        if checkpoint["stdout"]:
            print("stdout:")
            print(checkpoint["stdout"], end="" if checkpoint["stdout"].endswith("\n") else "\n")
        if checkpoint["stderr"]:
            print("stderr:")
            print(checkpoint["stderr"], end="" if checkpoint["stderr"].endswith("\n") else "\n")


def _replay(store: RunStore, run_id: str) -> None:
    row = store.get_run(run_id)
    print(f"replay {run_id} | {row['task_name']} | status={row['status']}")
    for event in store.get_events(run_id):
        payload = json.loads(event["payload_json"])
        step = "" if event["step_index"] is None else f" step={event['step_index'] + 1}"
        print(f"{event['sequence']:03d} {event['created_at']} {event['event_type']}{step} {json.dumps(payload, ensure_ascii=False)}")


def _demo(store: RunStore, *, keep: bool) -> int:
    import tempfile

    task_dir = Path(tempfile.mkdtemp(prefix="agentkernel-demo-"))
    task_path = task_dir / "task.yaml"
    task_path.write_text(
        "name: agentkernel-demo\n"
        "steps:\n"
        "  - name: prepare\n"
        f"    command: {sys.executable} -c \"print('checkpoint one')\"\n"
        "  - name: compute\n"
        f"    command: {sys.executable} -c \"print(sum(range(10)))\"\n"
        "  - name: finish\n"
        f"    command: {sys.executable} -c \"print('ready for replay')\"\n",
        encoding="utf-8",
    )
    run_id = TaskRunner(store).run(load_task(task_path))
    print(f"\nTry: agentkernel --db {store.database} replay {run_id}")
    if keep:
        print(f"Task kept at {task_path}")
    else:
        task_path.unlink(missing_ok=True)
        task_dir.rmdir()
    return 0


def _init_task(path: str, *, force: bool) -> int:
    destination = Path(path).expanduser().resolve()
    if destination.exists() and not force:
        print(f"file already exists: {destination}. Use --force to overwrite.", file=sys.stderr)
        return 2
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        "name: my-agent-task\n"
        "metadata:\n"
        "  owner: your-name\n"
        "steps:\n"
        "  - name: prepare\n"
        "    command: echo 'replace this command'\n"
        "    timeout_seconds: 300\n"
        "  - name: verify\n"
        "    command: echo 'add a verification step'\n",
        encoding="utf-8",
    )
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
