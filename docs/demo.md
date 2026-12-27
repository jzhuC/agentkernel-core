# Five-minute demo

This walkthrough shows the failure and recovery behavior without using a model API.

## 1. Create a task

```bash
agentkernel init task.yaml
```

Replace the second command with a command that fails once. Run it.

```bash
agentkernel --db .agentkernel/runs.db run task.yaml
```

The first successful step is now durable. The failed step has its stdout, stderr, exit code, and output hash in SQLite.

## 2. Fix and resume

Fix the task file while preserving its task name and step names. Then run:

```bash
agentkernel --db .agentkernel/runs.db resume RUN_ID --task-file task.yaml
```

AgentKernel skips the successful checkpoint and starts at the failed step. The resulting event stream contains both attempts.

## 3. Share the evidence

```bash
agentkernel --db .agentkernel/runs.db export RUN_ID --out trace.json
agentkernel --db .agentkernel/runs.db bundle RUN_ID --out run.zip
```

The bundle is safe to attach to an issue after checking the redacted trace. It contains no live execution capability and no environment snapshot.
