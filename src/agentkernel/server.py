"""Small dependency-free local timeline server."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import json

from . import __version__
from .export import trace_dict
from .store import RunStore


INDEX_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgentKernel timeline</title>
<style>
body{font:15px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#202124;background:#fafafa}
h1{margin-bottom:.25rem}.muted{color:#5f6368}table{width:100%;border-collapse:collapse;background:white;box-shadow:0 1px 4px #0001}
th,td{padding:.7rem;border-bottom:1px solid #eee;text-align:left}th{background:#f1f3f4}.status{font-weight:600}.run{font-family:ui-monospace,monospace}
a{color:#1967d2;text-decoration:none}a:hover{text-decoration:underline}#error{color:#b3261e}
</style></head><body><h1>AgentKernel</h1><p class="muted">Local run timeline · v__VERSION__</p>
<p id="error"></p><table><thead><tr><th>Run</th><th>Task</th><th>Status</th><th>Progress</th><th>Started</th></tr></thead><tbody id="runs"></tbody></table>
<script>
async function load(){try{const r=await fetch('/api/runs');if(!r.ok)throw Error(await r.text());const rows=await r.json();document.querySelector('#runs').innerHTML=rows.map(x=>`<tr><td class="run"><a href="/runs/${x.run_id}">${x.run_id}</a></td><td>${escapeHtml(x.task_name)}</td><td class="status">${escapeHtml(x.status)}</td><td>${x.current_step+1}/${x.total_steps}</td><td>${escapeHtml(x.started_at)}</td></tr>`).join('')||'<tr><td colspan="5">No runs yet</td></tr>'}catch(e){document.querySelector('#error').textContent=e}}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]))}load();setInterval(load,5000);
</script></body></html>"""


class TimelineHandler(BaseHTTPRequestHandler):
    database: str

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/health":
            self._json({"status": "ok", "version": __version__})
            return
        if path == "/api/runs":
            query = parse_qs(urlparse(self.path).query)
            try:
                limit = max(1, min(100, int(query.get("limit", [20])[0])))
            except ValueError:
                limit = 20
            with RunStore(self.database) as store:
                self._json([item.to_dict() for item in store.list_runs(limit)])
            return
        if path.startswith("/api/runs/"):
            run_id = path.removeprefix("/api/runs/").strip("/")
            try:
                with RunStore(self.database) as store:
                    self._json(trace_dict(store, run_id))
            except KeyError as exc:
                self._json({"error": str(exc)}, status=404)
            return
        if path.startswith("/runs/"):
            run_id = path.removeprefix("/runs/").strip("/")
            self._html(f"<!doctype html><meta charset='utf-8'><title>{run_id}</title><pre id='out'>Loading…</pre><script>fetch('/api/runs/{run_id}').then(r=>r.json()).then(x=>document.querySelector('#out').textContent=JSON.stringify(x,null,2))</script>")
            return
        if path == "/" or path == "/index.html":
            self._html(INDEX_HTML.replace("__VERSION__", __version__))
            return
        self._json({"error": "not found"}, status=404)

    def log_message(self, *_: object) -> None:
        return

    def _json(self, value: object, status: int = 200) -> None:
        body = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, value: str, status: int = 200) -> None:
        body = value.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def create_server(database: str | Path, host: str = "127.0.0.1", port: int = 8787) -> HTTPServer:
    handler = type("BoundTimelineHandler", (TimelineHandler,), {"database": str(Path(database).expanduser().resolve())})
    return HTTPServer((host, port), handler)


def serve(database: str | Path, host: str = "127.0.0.1", port: int = 8787) -> None:
    server = create_server(database, host, port)
    print(f"AgentKernel timeline at http://{host}:{server.server_port}/")
    try:
        server.serve_forever()
    finally:
        server.server_close()
