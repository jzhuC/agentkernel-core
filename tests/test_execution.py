from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from agentkernel.execution import DockerExecutor, ExecutionResult, LocalExecutor
from agentkernel.models import StepSpec, TaskSpec
from agentkernel.recording import RunRecorder
from agentkernel.runner import TaskRunner
from agentkernel.store import RunStore


class ExecutionTests(unittest.TestCase):
    def test_local_executor_runs_a_command(self) -> None:
        result = LocalExecutor().run(f"{sys.executable} -c \"print('hello')\"", cwd=None, env={}, timeout_seconds=5)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout.strip(), "hello")
        self.assertFalse(result.timed_out)

    def test_docker_command_has_no_network_and_does_not_include_env_values(self) -> None:
        command = DockerExecutor(image="example:test").build_command("echo ok", cwd="/tmp", env_keys=["TOKEN"])
        self.assertIn("none", command)
        self.assertIn("--read-only", command)
        self.assertIn("TOKEN", command)
        self.assertNotIn("secret-value", command)

    def test_recorder_persists_model_tool_and_memory_events(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec("instrumented", [StepSpec("step", "true")], workdir=temp)
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None).run(task)
                recorder = RunRecorder(store, run_id)
                recorder.model_call(provider="local", model="mock", input_tokens=2, output_tokens=3)
                recorder.tool_call(tool="search", status="ok", token="sk-test_12345678901234567890")
                recorder.memory_event(operation="write", namespace="project")
                event_types = [row["event_type"] for row in store.get_events(run_id)]
                self.assertEqual(event_types[-3:], ["model_call", "tool_call", "memory_event"])
                payload = store.get_events(run_id)[-2]["payload_json"]
                self.assertNotIn("sk-test_12345678901234567890", payload)

    def test_runner_accepts_a_custom_executor(self) -> None:
        class FakeExecutor:
            def run(self, command, *, cwd, env, timeout_seconds):
                return ExecutionResult(0, f"executed:{command}\n", "")

        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec("custom", [StepSpec("one", "virtual-tool")], workdir=temp)
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None, executor=FakeExecutor()).run(task)
                self.assertEqual(store.get_run(run_id)["status"], "succeeded")
                self.assertIn("executed:virtual-tool", store.get_checkpoints(run_id)[0]["stdout"])
