from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .raft import Cluster, Task


class ApiServer:
    def __init__(self, cluster: Cluster, node_id: int, host: str = "127.0.0.1", port: int = 0) -> None:
        self.cluster, self.node_id, self.host, self.port = cluster, node_id, host, port
        cluster.nodes[node_id].api_server = self
        self.httpd = ThreadingHTTPServer((host, port), self._handler())
        self.port = self.httpd.server_address[1]

    def _handler(self):
        cluster, node_id = self.cluster, self.node_id
        class Handler(BaseHTTPRequestHandler):
            def _send(self, status: int, payload: dict) -> None:
                raw = json.dumps(payload, ensure_ascii=False).encode()
                self.send_response(status); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if path == "/status": self._send(200, cluster.nodes[node_id].status()); return
                if path.startswith("/tasks/"):
                    try: requested = int(path.rsplit("/", 1)[1])
                    except ValueError: self._send(400, {"error": "invalid node_id"}); return
                    if requested not in cluster.nodes: self._send(404, {"error": "unknown node"}); return
                    tasks = cluster.nodes[requested].task_dicts()
                    self._send(200, {"node_id": requested, "tasks": tasks, "count": len(tasks)}); return
                if path == "/internal/tasks": self._send(200, {"tasks": cluster.nodes[node_id].task_dicts()}); return
                self._send(404, {"error": "not found"})

            def do_POST(self) -> None:
                path = urlparse(self.path).path
                length = int(self.headers.get("Content-Length", "0"))
                try: body = json.loads(self.rfile.read(length) or b"{}")
                except json.JSONDecodeError: self._send(400, {"error": "invalid JSON"}); return
                if path == "/task":
                    data = str(body.get("data", ""))
                    result = cluster.submit_task(node_id, data)
                    self._send(201 if result["status"] == "success" else 409, result); return
                if path == "/internal/task":
                    task = body.get("task")
                    if not task: self._send(400, {"error": "task is required"}); return
                    accepted = cluster.nodes[node_id].receive_task(Task(**task))
                    self._send(200 if accepted else 503, {"accepted": accepted}); return
                self._send(404, {"error": "not found"})

            def log_message(self, *_args) -> None: return
        return Handler

    def start(self) -> None:
        import threading
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown(); self.httpd.server_close()
