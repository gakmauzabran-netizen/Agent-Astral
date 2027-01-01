"""Tests for tools, the agent loop, and the four-agent board."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request
from pathlib import Path

from agent_astral.agent import run_agent
from agent_astral.agents import AgentSpec
from agent_astral.config import Settings
from agent_astral.llm import ModelResponse, ToolCall
from agent_astral.demo import DEMO_TASK
from agent_astral.mock import DemoModel
from agent_astral.orchestrator import run_orchestrator
from agent_astral.tools import ToolRegistry
from agent_astral.web import Handler


class ScriptedClient:
    def __init__(self, responses: list[ModelResponse]) -> None:
        self.responses = list(responses)

    def complete(self, messages, tools, system="", agent_key=""):
        del messages, tools, system, agent_key
        return self.responses.pop(0)


class ToolTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "notes.txt").write_text("hello\nworld\n", encoding="utf-8")
        self.registry = ToolRegistry(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_list_and_read(self) -> None:
        self.assertIn("notes.txt", self.registry.run("list_files", {}))
        self.assertEqual(self.registry.run("read_file", {"path": "notes.txt"}), "hello\nworld\n")

    def test_path_escape_is_blocked(self) -> None:
        output = self.registry.run("read_file", {"path": "../etc/passwd"})
        self.assertTrue(output.startswith("ERROR:"))

    def test_calculate(self) -> None:
        self.assertEqual(self.registry.run("calculate", {"expression": "2+3*4"}), "14")
        self.assertEqual(
            self.registry.run("calculate", {"expression": "1e3/4", "unit": "units"}),
            "250 units",
        )

    def test_calculate_rejects_code(self) -> None:
        output = self.registry.run(
            "calculate",
            {"expression": "__import__('os').system('echo hi')"},
        )
        self.assertTrue(output.startswith("ERROR:"))

    def test_unknown_tool(self) -> None:
        self.assertTrue(self.registry.run("shell", {}).startswith("ERROR:"))


class AgentLoopTests(unittest.TestCase):
    def test_tool_then_final(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.txt").write_text("hello", encoding="utf-8")
            registry = ToolRegistry(root)
            client = ScriptedClient(
                [
                    ModelResponse(
                        "",
                        (ToolCall("call_1", "read_file", {"path": "note.txt"}),),
                    ),
                    ModelResponse("The file says hello"),
                ]
            )
            events: list[dict] = []
            spec = AgentSpec("a", "Agent A", "test", "You are a test agent.", max_steps=3)
            result = run_agent(
                spec,
                "read the note",
                "",
                registry,
                client,
                Settings(workspace=root),
                events.append,
            )

            self.assertEqual(result.final_text, "The file says hello")
            self.assertEqual(result.tool_calls, 1)
            self.assertEqual(
                [event["type"] for event in events],
                ["agent.started", "tool.call", "tool.result", "agent.completed"],
            )
            self.assertEqual(events[1]["tool"], "read_file")


class OrchestratorTests(unittest.TestCase):
    def test_demo_board_and_numbers(self) -> None:
        workspace = Path(__file__).resolve().parents[1] / "examples" / "data"
        settings = Settings(workspace=workspace, use_mock=True)
        result = run_orchestrator(
            DEMO_TASK,
            workspace,
            settings,
            DemoModel(),
            lambda _event: None,
        )

        self.assertEqual(
            [agent.key for agent in result.agents],
            ["planner", "researcher", "engineer", "reviewer"],
        )
        self.assertIn("2.7648 TB/day", result.final_answer)
        self.assertIn("1.493 PB", result.final_answer)
        self.assertGreaterEqual(sum(agent.tool_calls for agent in result.agents), 4)
        self.assertEqual(result.events[0]["type"], "run.started")
        self.assertEqual(result.events[-1]["type"], "run.completed")


class WebApiTests(unittest.TestCase):
    def test_api_run_returns_board(self) -> None:
        from http.server import ThreadingHTTPServer

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            body = json.dumps(
                {
                    "task": "Read the workspace and return a one-line summary.",
                    "workspace": str(Path(__file__).resolve().parents[1] / "examples" / "data"),
                    "model": "test-model",
                    "mock": True,
                }
            ).encode("utf-8")
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/run",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.load(response)
            self.assertEqual(len(payload["agents"]), 4)
            self.assertTrue(payload["final_answer"])
            self.assertGreaterEqual(len(payload["events"]), 2)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()