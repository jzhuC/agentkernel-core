# AgentKernel

**Checkpointed, replayable runs for long-running AI agent tasks.**

[![Tests](https://github.com/jzhuC/agentkernel-core/actions/workflows/test.yml/badge.svg)](https://github.com/jzhuC/agentkernel-core/actions/workflows/test.yml)

AgentKernel is designed for the point where an agent stops being a chat response and starts being a job that can fail, resume, and leave evidence behind.

AgentKernel is a local-first runtime for work that can take minutes or hours. It records each step in SQLite, saves durable checkpoints, resumes after a crash, and replays a run without calling a model or a tool again.

The first release intentionally has no cloud service and no model dependency. A task is a sequence of commands today. Model and MCP adapters can be added without changing the run ledger.

## Why AgentKernel

Agent runs are harder to debug than ordinary scripts. They call models, tools, browsers, and sub-agents, then fail halfway through. A useful runtime must answer four questions.

- What actually ran?
- Which step failed first?
- Can the run continue without repeating completed work?
- Can another person inspect the run without reproducing side effects?

AgentKernel treats every run as an append-only event stream with step-level checkpoints.

## Quickstart

Requires Python 3.10 or newer.

```bash
git clone https://github.com/jzhuC/agentkernel-core.git
cd agentkernel-core
python -m venv .venv
. .venv/bin/activate
pip install -e .
```

Run the included task.

```bash
agentkernel --db .agentkernel/runs.db run examples/basic.yaml
agentkernel --db .agentkernel/runs.db list
```

Inspect the latest run by copying its id from `list`.

```bash
agentkernel --db .agentkernel/runs.db inspect RUN_ID
agentkernel --db .agentkernel/runs.db replay RUN_ID
agentkernel --db .agentkernel/runs.db export RUN_ID --out trace.json
agentkernel --db .agentkernel/runs.db bundle RUN_ID --out run.zip
```

Open the local run timeline in a browser.

```bash
agentkernel --db .agentkernel/runs.db serve
```

The server binds to `127.0.0.1` by default and exposes a small HTML timeline plus JSON endpoints for runs and traces.

The demo is self-contained and uses only Python subprocesses.

```bash
agentkernel --db /tmp/agentkernel-demo.db demo
```

Create a starter task file in a new project.

```bash
agentkernel init task.yaml
```

## Task format

JSON and YAML are supported.

```yaml
name: data-pipeline
workdir: .
metadata:
  owner: research
steps:
  - name: prepare
    command: python scripts/prepare.py
    timeout_seconds: 60
  - name: train
    command: python scripts/train.py --epochs 2
    timeout_seconds: 3600
    max_output_chars: 100000
    env:
      PYTHONUNBUFFERED: "1"
  - name: report
    command: python scripts/report.py
    continue_on_error: false
```

Each completed step records redacted stdout, redacted stderr, exit code, timestamps, and an output hash. `resume` skips successful checkpoints and reruns incomplete or failed steps. `export` writes the stable JSON trace schema. `bundle` creates a shareable ZIP with the trace, a summary, and a SHA-256 manifest.

When a command itself contains a credential, the persisted task specification contains a redacted command. Resume from the original task file so the command can be reconstructed.

```bash
agentkernel --db .agentkernel/runs.db resume RUN_ID --task-file task.yaml
```

## Execution backends

Local execution is the default for trusted development tasks. For a stronger boundary, run a task in Docker.

```bash
agentkernel --db .agentkernel/runs.db run task.yaml \
  --executor docker --docker-image python:3.11-slim
```

The Docker backend disables network access, uses a read-only container root, mounts only the task working directory, and gives `/tmp` a short-lived in-memory filesystem. Add your own container policy and resource limits for production deployments.

## Instrument an Agent framework

The run ledger is available to Python integrations through `RunRecorder`.

```python
from agentkernel.recording import RunRecorder
from agentkernel.store import RunStore

with RunStore(".agentkernel/runs.db") as store:
    recorder = RunRecorder(store, run_id)
    recorder.model_call(provider="openai", model="gpt-5", input_tokens=120)
    recorder.tool_call(tool="browser.open", status="ok", latency_ms=240)
    recorder.memory_event(operation="read", namespace="project")
```

Custom event payloads are redacted before persistence and appear in the same replayable trace as task steps.

## Current scope

The alpha release provides:

- a Python CLI
- SQLite event and checkpoint storage
- sequential task execution
- timeout and environment support
- resume after failure or interruption
- offline event replay
- human-readable inspection
- credential redaction for common token formats
- portable JSON trace and ZIP bundle export

## Design goals

- Local-first by default
- Provider-neutral run records
- Explicit side effects and resumable checkpoints
- Portable traces that can be inspected without live credentials
- Small core with adapters around it

## Roadmap

### v0.2

- structured tool adapters
- Docker execution backend
- artifact manifests and downloadable run bundles
- broader redaction rules and configurable policies
- a stable trace schema with versioned migrations

### v0.3

- MCP tool proxy
- pause and resume through a local API
- web timeline for runs
- deterministic replay with recorded tool responses
- GitHub Actions integration

### v0.4

- Slurm and Kubernetes backends
- concurrent jobs with resource budgets
- framework adapters for common agent runtimes
- run comparison and regression gates

## Safety

The alpha runner executes task commands through the local shell. Use it only with task files you trust. Do not point it at untrusted task files. Sandboxed execution is planned for the next release.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Good first contributions include storage tests, trace schema examples, redaction rules, and adapters that do not change the core runner.

See [docs/demo.md](docs/demo.md) for a failure-and-recovery walkthrough.

## License

MIT. See [LICENSE](LICENSE).
