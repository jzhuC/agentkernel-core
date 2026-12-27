# Architecture

## Run ledger

Every run has a stable id, a serialized task specification, a status, and a sequence of events. Events are append-only. Step checkpoints hold the latest materialized state for each step.

```text
task file -> TaskSpec -> TaskRunner -> Executor -> RunStore(SQLite)
                              |
                              +-> local subprocess or Docker container
                              +-> step checkpoint
                              +-> event stream
```

The event stream is the source for replay. The checkpoint table is the fast path for resume and inspection.

Framework adapters can use `RunRecorder` to append model, tool, memory, or custom events to the same ledger. The recorder does not require a particular Agent framework.

The optional timeline server opens the same SQLite database per request. It binds to localhost by default and serves a small HTML view plus read-only JSON endpoints.

## Resume semantics

Successful steps are skipped. A failed, timed-out, or interrupted step is eligible for rerun. A task can also be forced to start at a selected zero-based step with `--from-step`.

The alpha release does not claim exactly-once semantics. A step may have side effects before a process exits. Future adapters should expose idempotency keys and compensation hooks where the underlying tool supports them.

## Extension points

The next stable boundary is a tool adapter that converts model or MCP calls into event records. The runner should remain independent of a specific model provider. A Docker backend can later replace `subprocess.run` while preserving the same run ledger.
