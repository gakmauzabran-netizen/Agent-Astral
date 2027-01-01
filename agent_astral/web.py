"""Tiny stdlib web server for the Agent-Astral preview UI and game."""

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
from .demo import DEMO_TASK, build_client_for
from .orchestrator import run_orchestrator
from .scenarios import GAME_DIR, PRESETS, agents_from_payload, run_preset, write_game_outputs
from .skills import skills_catalog

STATIC_DIR = Path(__file__).resolve().parent / "static"


class Handler(BaseHTTPRequestHandler):
    server_version = "AgentAstral/0.2"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: object) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, path: Path, content_type: str) -> None:
        try:
            self._send(200, path.read_bytes(), content_type)
        except FileNotFoundError:
            self._json(404, {"error": "not found"})

    def _static_file(self, relative: str, content_type: str) -> None:
        self._file(STATIC_DIR / relative, content_type)

    def _content_type(self, path: Path) -> str:
        suffix = path.suffix.lower()
        return {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".md": "text/markdown; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }.get(suffix, "application/octet-stream")

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._static_file("index.html", "text/html; charset=utf-8")
        elif parsed.path == "/app.js":
            self._static_file("app.js", "text/javascript; charset=utf-8")
        elif parsed.path == "/styles.css":
            self._static_file("styles.css", "text/css; charset=utf-8")
        elif parsed.path == "/api/config":
            self._json(
                200,
                {
                    "model": DEFAULT_MODEL,
                    "mock": True,
                    "workspace": str(DEFAULT_WORKSPACE),
                    "skills": skills_catalog(),
                    "presets": list(PRESETS.values()),
                },
            )
        elif parsed.path == "/api/stream":
            self._stream(self._payload_from_query(parsed))
        elif parsed.path == "/game/" or parsed.path.startswith("/game/"):
            self._serve_game(parsed.path)
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path not in {"/api/run", "/api/stream"}:
            self._json(404, {"error": "not found"})
            return
        try:
            payload = self._read_json()
        except ValueError:
            self._json(400, {"error": "invalid JSON"})
            return
        if parsed.path == "/api/run":
            try:
                result = _run_payload(payload)
            except Exception as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(200, result.to_dict())
        else:
            self._stream(payload)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw or b"{}")
        if not isinstance(data, dict):
            raise ValueError("payload must be a JSON object")
        return data

    def _payload_from_query(self, parsed) -> dict:
        query = parse_qs(parsed.query)
        payload: dict = {}
        if "preset" in query:
            payload["preset"] = query["preset"][0]
        if "mission" in query:
            payload["mission"] = query["mission"][0]
        if "leader_key" in query:
            payload["leader_key"] = query["leader_key"][0]
        if "agents" in query:
            payload["agents"] = json.loads(query["agents"][0])
        if "workspace" in query:
            payload["workspace"] = query["workspace"][0]
        if "mock" in query:
            payload["mock"] = query["mock"][0]
        return payload

    def _stream(self, payload: dict) -> None:
        events: queue.Queue = queue.Queue()

        def runner() -> None:
            try:
                _run_payload(payload, sink=events.put)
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

    def _serve_game(self, path: str) -> None:
        relative = path[len("/game/") :] or "index.html"
        game_root = GAME_DIR.resolve()
        target = (game_root / relative).resolve()
        if target != game_root and game_root not in target.parents:
            self._json(404, {"error": "not found"})
            return
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            self._json(404, {"error": "not found"})
            return
        self._file(target, self._content_type(target))

    def log_message(self, fmt: str, *args) -> None:
        print(f"[astral] {self.address_string()} - {fmt % args}")


def _settings_from_payload(payload: dict) -> Settings:
    workspace = Path(payload.get("workspace") or DEFAULT_WORKSPACE).resolve()
    mock = payload.get("mock", True)
    if isinstance(mock, str):
        use_mock = None if mock.lower() == "auto" else mock.lower() in {"1", "true", "yes", "on"}
    else:
        use_mock = bool(mock)
    return Settings(
        model=str(payload.get("model") or DEFAULT_MODEL),
        workspace=workspace,
        use_mock=use_mock,
    )


def _run_payload(payload: dict, sink=None) -> object:
    preset_id = payload.get("preset")
    settings = _settings_from_payload(payload)

    if preset_id in PRESETS:
        if payload.get("agents") or payload.get("mission"):
            preset = PRESETS[preset_id]
            agents = agents_from_payload(payload.get("agents") or preset["agents"])
            mission = str(payload.get("mission") or preset["mission"])
            leader_key = str(payload.get("leader_key") or preset["leader_key"])
            brief = "\n\n".join(
                [mission]
                + [
                    f"{agent.name}: {agent.task or mission}\nInstructions: {agent.instructions or 'none'}\nSkills: {', '.join(agent.skills) or 'none'}"
                    for agent in agents
                ]
            )
            client = build_client_for(settings, agents, preset_id, brief)
            result = run_orchestrator(
                mission,
                settings.workspace,
                settings,
                client,
                sink,
                agents=agents,
                leader_key=leader_key,
                finalize=write_game_outputs if preset_id == "motorcycle_game" else None,
            )
            return result

        return run_preset(
            preset_id,
            settings,
            payload.get("workspace") or settings.workspace,
            sink,
            write_artifacts=(preset_id == "motorcycle_game"),
        )

    mission = str(payload.get("mission") or payload.get("task") or DEMO_TASK)
    agents = agents_from_payload(payload.get("agents") or PRESETS["log_index"]["agents"])
    leader_key = str(payload.get("leader_key") or agents[0].key)
    brief = "\n\n".join(
        [mission]
        + [
            f"{agent.name}: {agent.task or mission}\nInstructions: {agent.instructions or 'none'}\nSkills: {', '.join(agent.skills) or 'none'}"
            for agent in agents
        ]
    )
    client = build_client_for(settings, agents, "custom", brief)
    return run_orchestrator(
        mission,
        settings.workspace,
        settings,
        client,
        sink,
        agents=agents,
        leader_key=leader_key,
    )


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