# Instrumentation guide

AgentKernel has two integration boundaries.

## Task execution

Use `TaskRunner` when the unit of work is a sequence of commands and each command can be resumed independently. Choose `LocalExecutor` for trusted development work and `DockerExecutor` for a network-disabled container boundary.

## Agent events

Use `RunRecorder` when an existing Agent framework already owns execution. Create a run with the normal task runner, then pass its id to the recorder.

```python
with RunStore("runs.db") as store:
    recorder = RunRecorder(store, run_id)
    recorder.record("retrieval", {"index": "docs", "hits": 8})
    recorder.model_call(provider="local", model="qwen", input_tokens=100, output_tokens=40)
    recorder.tool_call(tool="shell", status="ok", latency_ms=12)
```

Event names are short tokens without whitespace. Payloads are JSON-compatible values. Common credentials are redacted before SQLite persistence and bundle export.
