from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agentkernel.config import load_task
from agentkernel.cli import main


class ConfigTests(unittest.TestCase):
    def test_yaml_task_resolves_relative_workdir(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task_file = Path(temp) / "task.yaml"
            task_file.write_text("name: sample\nworkdir: .\nsteps:\n  - command: echo ok\n", encoding="utf-8")
            task = load_task(task_file)
            self.assertEqual(task.name, "sample")
            self.assertEqual(task.workdir, str(Path(temp).resolve()))
            self.assertEqual(task.steps[0].name, "step-1")

    def test_init_creates_a_starter_task(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "starter.yaml"
            self.assertEqual(main(["init", str(target)]), 0)
            self.assertTrue(target.exists())
            self.assertEqual(load_task(target).name, "my-agent-task")
            self.assertEqual(main(["init", str(target)]), 2)

    def test_failed_run_returns_nonzero_for_ci(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "fail.yaml"
            target.write_text("name: fail\nsteps:\n  - command: false\n", encoding="utf-8")
            self.assertEqual(main(["--db", str(Path(temp) / "runs.db"), "run", str(target)]), 1)


if __name__ == "__main__":
    unittest.main()
