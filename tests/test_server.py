from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen

from agentkernel.models import StepSpec, TaskSpec
from agentkernel.runner import TaskRunner
from agentkernel.server import create_server
from agentkernel.store import RunStore


class ServerTests(unittest.TestCase):
    def test_health_and_runs_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "runs.db"
            with RunStore(db) as store:
                TaskRunner(store, output=None).run(TaskSpec("web", [StepSpec("one", "true")], workdir=temp))
            server = create_server(db, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/health") as response:
                    health = json.loads(response.read())
                self.assertEqual(health["status"], "ok")
                with urlopen(base + "/api/runs") as response:
                    runs = json.loads(response.read())
                self.assertEqual(len(runs), 1)
                self.assertEqual(runs[0]["task_name"], "web")
                with urlopen(base + "/") as response:
                    self.assertIn(b"AgentKernel", response.read())
            finally:
                server.shutdown()
                thread.join(timeout=2)
                server.server_close()
