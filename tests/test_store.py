from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agentkernel.models import StepSpec, TaskSpec
from agentkernel.export import trace_dict, write_bundle, write_trace
from agentkernel.store import RunStore


class RunStoreTests(unittest.TestCase):
    def test_run_events_and_checkpoints_are_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "runs.db"
            task = TaskSpec("unit", [StepSpec("one", "echo one")], workdir=temp)
            with RunStore(db) as store:
                run_id = store.create_run(task)
                store.start_step(run_id, 0, "one")
                store.finish_step(run_id, 0, status="succeeded", exit_code=0, stdout="one\n", stderr="", output_hash="abc")
                store.finish_run(run_id, "succeeded")

            with RunStore(db) as reopened:
                row = reopened.get_run(run_id)
                self.assertEqual(row["status"], "succeeded")
                self.assertEqual(len(reopened.get_checkpoints(run_id)), 1)
                self.assertEqual(reopened.get_checkpoints(run_id)[0]["output_hash"], "abc")
                self.assertEqual([e["event_type"] for e in reopened.get_events(run_id)], [
                    "run_started", "step_started", "step_finished", "run_finished"
                ])

                trace = trace_dict(reopened, run_id)
                self.assertEqual(trace["schema"], "agentkernel.trace/v0.1")
                json_path = write_trace(reopened, run_id, Path(temp) / "trace.json")
                zip_path = write_bundle(reopened, run_id, Path(temp) / "run.zip")
                self.assertTrue(json_path.exists())
                self.assertTrue(zip_path.exists())


if __name__ == "__main__":
    unittest.main()
