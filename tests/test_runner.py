from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

from agentkernel.models import StepSpec, TaskSpec
from agentkernel.runner import TaskRunner
from agentkernel.store import RunStore


class RunnerTests(unittest.TestCase):
    def test_successful_steps_are_skipped_on_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / "marker.txt"
            task = TaskSpec(
                "resume",
                [
                    StepSpec("first", f"{sys.executable} -c \"from pathlib import Path; Path(r'{marker}').write_text('first')\""),
                    StepSpec("second", f"{sys.executable} -c \"raise SystemExit(3)\""),
                ],
                workdir=temp,
            )
            with RunStore(Path(temp) / "runs.db") as store:
                runner = TaskRunner(store, output=None)
                run_id = runner.run(task)
                self.assertEqual(store.get_run(run_id)["status"], "failed")
                self.assertEqual(marker.read_text(), "first")
                runner.run(task, run_id=run_id, from_step=1)
                self.assertEqual(store.get_run(run_id)["status"], "failed")
                self.assertEqual(len(store.get_checkpoints(run_id)), 2)

    def test_timeout_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec("timeout", [StepSpec("sleep", f"{sys.executable} -c \"import time; time.sleep(2)\"", timeout_seconds=0.05)], workdir=temp)
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None).run(task)
                checkpoint = store.get_checkpoints(run_id)[0]
                self.assertEqual(checkpoint["status"], "timed_out")
                self.assertEqual(store.get_run(run_id)["status"], "failed")

    def test_common_secrets_are_redacted_before_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec(
                "redaction",
                [StepSpec("emit", f"{sys.executable} -c \"print('token=sk-test_12345678901234567890')\"")],
                workdir=temp,
            )
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None).run(task)
                checkpoint = store.get_checkpoints(run_id)[0]
                self.assertNotIn("sk-test_12345678901234567890", checkpoint["stdout"])
                self.assertIn("REDACTED", checkpoint["stdout"])

    def test_output_is_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec(
                "bounded",
                [StepSpec("emit", f"{sys.executable} -c \"print('x' * 2000)\"", max_output_chars=1000)],
                workdir=temp,
            )
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None).run(task)
                stdout = store.get_checkpoints(run_id)[0]["stdout"]
                self.assertLessEqual(len(stdout), 1050)
                self.assertIn("truncated", stdout)

    def test_resume_rejects_a_different_task_shape(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task = TaskSpec("shape", [StepSpec("one", "true")], workdir=temp)
            other = TaskSpec("shape", [StepSpec("different", "true")], workdir=temp)
            with RunStore(Path(temp) / "runs.db") as store:
                run_id = TaskRunner(store, output=None).run(task)
                with self.assertRaises(ValueError):
                    TaskRunner(store, output=None).run(other, run_id=run_id)


if __name__ == "__main__":
    unittest.main()
