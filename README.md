# AgentKernel

**Checkpointed, replayable runs for long-running AI agent tasks.**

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
git clone https://github.com/your-org/agentkernel-core.git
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
