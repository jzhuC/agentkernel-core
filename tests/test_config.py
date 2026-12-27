from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agentrun.config import load_task


class ConfigTests(unittest.TestCase):
    def test_yaml_task_resolves_relative_workdir(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            task_file = Path(temp) / "task.yaml"
            task_file.write_text("name: sample\nworkdir: .\nsteps:\n  - command: echo ok\n", encoding="utf-8")
            task = load_task(task_file)
            self.assertEqual(task.name, "sample")
            self.assertEqual(task.workdir, str(Path(temp).resolve()))
            self.assertEqual(task.steps[0].name, "step-1")


if __name__ == "__main__":
    unittest.main()
