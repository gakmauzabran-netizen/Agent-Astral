"""Tiny stdlib web server for the Agent-Astral preview UI."""

from __future__ import annotations

import argparse
import json
import queue
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .config import DEFAULT_MODEL, DEFAULT_WORKSPACE, Settings
from .demo import DEMO_TASK, build_client, run_demo
from .tools import ToolRegistry

WEB_DIR = Path(__file__).resolve().parent / "static"


class Handler(BaseHTTPRequestHandler):
    server_version = "AgentAstral/0.1"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: object) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, relative: str, content_type: str) -> None:
        path = WEB_DIR / relative
        try:
            self._send(200, path.read_bytes(), content_type)
        except FileNotFoundError:
            self._json(404, {"error": "not found"})

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._file("index.html", "text/html; charset=utf-8")
        elif parsed.path == "/app.js":
            self._file("app.js", "text/javascript; charset=utf-8")
        elif parsed.path == "/styles.css":
            self._file("styles.css", "text/css; charset=utf-8")
        elif parsed.path == "/api/config":
            workspace = Path(self._query_value(parsed, "workspace", DEFAULT_WORKSPACE)).resolve()
            settings = Settings(
                model=self._query_value(parsed, "model", DEFAULT_MODEL),
                workspace=workspace,
            )
            registry = ToolRegistry(workspace)
            self._json(
                200,
                {
                    "model": settings.model,
                    "mock": settings.resolved_mock,
                    "workspace": str(workspace),
                    "agents": [
                        {"key": spec.key, "name": spec.name, "role": spec.role}
                        for spec in _agent_specs()
                    ],
                    "tools": registry.specs(),
                },
            )
        elif parsed.path == "/api/stream":
            self._stream(parsed)
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/run":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid JSON"})
            return
        task = str(payload.get("task") or DEMO_TASK)
        workspace = Path(payload.get("workspace") or DEFAULT_WORKSPACE).resolve()
        settings = Settings(
            model=str(payload.get("model") or DEFAULT_MODEL),
            workspace=workspace,
            use_mock=bool(payload.get("mock", False)),
        )
        result = run_demo(settings, task=task, workspace=workspace)
        self._json(200, result.to_dict())

    def _query_value(self, parsed, name: str, default: str) -> str:
        values = parse_qs(parsed.query).get(name)
        return values[0] if values else default

    def _stream(self, parsed) -> None:
        task = self._query_value(parsed, "task", DEMO_TASK)
        workspace = Path(self._query_value(parsed, "workspace", DEFAULT_WORKSPACE)).resolve()
        raw_mock = self._query_value(parsed, "mock", "auto")
        use_mock = None if raw_mock == "auto" else raw_mock == "1"
        settings = Settings(
            model=self._query_value(parsed, "model", DEFAULT_MODEL),
            workspace=workspace,
            use_mock=use_mock,
        )
        client = build_client(settings)
        events: queue.Queue = queue.Queue()

        def runner() -> None:
            try:
                run_demo(settings, task=task, workspace=workspace, sink=events.put)
            except Exception as exc:  # surface failures in the UI
                events.put({"type": "run.error", "ts": time.time(), "message": str(exc)})
            finally:
                events.put(None)

        threading.Thread(target=runner, daemon=True).start()

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        try:
            self.wfile.write(b"retry: 1000\n\n")
            while True:
                event = events.get()
                if event is None:
                    break
                self.wfile.write(f"data: {json.dumps(event)}\n\n".encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, fmt: str, *args) -> None:
        print(f"[astral] {self.address_string()} - {fmt % args}")


def _agent_specs():
    from .agents import build_agents

    return build_agents(DEFAULT_MODEL)


def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    workspace: Path | str = DEFAULT_WORKSPACE,
    open_browser: bool = False,
) -> None:
    workspace = Path(workspace).resolve()
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"Agent-Astral preview UI running at {url}")
    print(f"Workspace: {workspace}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Agent-Astral preview UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    serve(args.host, args.port, Path(args.workspace), args.open)