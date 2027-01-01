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
from agent_astral.scenarios import GAME_DIR, agents_from_payload, run_motorcycle_game
from agent_astral.tools import ToolRegistry
from agent_astral.web import Handler


class RecordingClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def complete(self, messages, tools, system="", agent_key=""):
        del tools
        self.calls.append(
            {
                "agent": agent_key,
                "system": system,
                "user": messages[-1]["content"] if messages else "",
            }
        )
        return ModelResponse(text=f"report from {agent_key}")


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
                    "preset": "log_index",
                    "workspace": str(Path(__file__).resolve().parents[1] / "examples" / "data"),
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


class CrewConfigurationTests(unittest.TestCase):
    def test_leader_runs_first_and_skills_reach_the_prompt(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents = [
                AgentSpec(
                    key="b",
                    name="Beta",
                    role="Worker",
                    system="You are Beta.",
                    task="beta task",
                    skills=("javascript",),
                    model="model-b",
                ),
                AgentSpec(
                    key="a",
                    name="Alpha",
                    role="Lead",
                    system="You are Alpha.",
                    task="alpha task",
                    skills=("game-design",),
                    model="model-a",
                ),
            ]
            client = RecordingClient()
            result = run_orchestrator(
                "the mission",
                root,
                Settings(workspace=root, use_mock=True),
                client,
                agents=agents,
                leader_key="b",
            )

            self.assertEqual([agent.key for agent in result.agents], ["b", "a"])
            self.assertEqual(result.leader_key, "b")
            self.assertTrue(result.agents[0].is_leader)
            self.assertFalse(result.agents[1].is_leader)
            self.assertIn("JavaScript", client.calls[0]["system"])
            self.assertIn("beta task", client.calls[0]["user"])
            self.assertIn("Game design", client.calls[1]["system"])
            self.assertIn("alpha task", client.calls[1]["user"])


class PayloadTests(unittest.TestCase):
    def test_agents_from_payload_accepts_skills(self) -> None:
        agents = agents_from_payload(
            [{"key": "x", "name": "X", "task": "do it", "skills": ["javascript"]}]
        )
        self.assertEqual(agents[0].key, "x")
        self.assertEqual(agents[0].skills, ("javascript",))

    def test_agents_from_payload_rejects_unknown_skill(self) -> None:
        with self.assertRaises(ValueError):
            agents_from_payload([{"key": "x", "skills": ["not-a-skill"]}])


class GamePresetTests(unittest.TestCase):
    def test_game_preset_writes_and_verifies_artifacts(self) -> None:
        settings = Settings(use_mock=True)
        result = run_motorcycle_game(settings)

        self.assertEqual(result.leader_key, "lead")
        self.assertEqual(
            [agent.key for agent in result.agents],
            ["lead", "developer", "artist", "qa"],
        )
        self.assertIn("Automated verification", result.final_answer)
        self.assertNotIn("FAIL —", result.final_answer)
        self.assertTrue((GAME_DIR / "index.html").exists())
        self.assertTrue((GAME_DIR / "game.js").exists())
        self.assertTrue((GAME_DIR / "qa-report.md").exists())
        self.assertIn("requestAnimationFrame", (GAME_DIR / "game.js").read_text(encoding="utf-8"))

    def test_stream_final_event_includes_verification(self) -> None:
        events: list[dict] = []
        result = run_motorcycle_game(Settings(use_mock=True), sink=events.append)
        completed = [event for event in events if event["type"] == "run.completed"][-1]

        self.assertIn("Automated verification", completed["final_answer"])
        self.assertIn("PASS —", completed["final_answer"])
        self.assertEqual(result.final_answer, completed["final_answer"])


if __name__ == "__main__":
    unittest.main()