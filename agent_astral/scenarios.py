"""Bundled presets and the motorcycle-game artifact writer."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Callable

from .agents import AgentSpec, build_agents
from .demo import DEMO_TASK, build_client_for
from .orchestrator import OrchestratorResult, run_orchestrator
from .skills import get_skill

GAME_DIR = Path(__file__).resolve().parent.parent / "examples" / "motorcycle-game"
Sink = Callable[[dict], None]


def _agent_dict(agent: AgentSpec) -> dict:
    return {
        "key": agent.key,
        "name": agent.name,
        "role": agent.role,
        "model": agent.model,
        "instructions": agent.instructions,
        "task": agent.task,
        "skills": list(agent.skills),
        "max_steps": agent.max_steps,
    }


def _log_preset() -> dict:
    tasks = {
        "planner": "Plan the log-index analysis: read the workspace, extract constraints, calculate volume, and define what the reviewer must check.",
        "researcher": "List and read the workspace files; report exact requirements, numbers, assumptions, and citations.",
        "engineer": "Calculate daily and replicated storage volume, then propose a concrete segment/index layout with trade-offs.",
        "reviewer": "Check the numbers, units, assumptions, and risks; produce the final recommendation.",
    }
    agents = [
        replace(agent, task=tasks.get(agent.key, ""))
        for agent in build_agents("claude-sonnet-4-5")
    ]
    return {
        "id": "log_index",
        "name": "Log index (4 agents)",
        "mission": DEMO_TASK,
        "leader_key": "planner",
        "agents": [_agent_dict(agent) for agent in agents],
    }


MOTORCYCLE_PRESET = {
    "id": "motorcycle_game",
    "name": "Motorcycle game (4 agents)",
    "mission": (
        "Build a playable motorcycle endless-run game with a canvas, steering, "
        "traffic, coins, score, best score, restart, and a QA report. Use four "
        "agents: a director/lead, an engineer, an art director, and a QA engineer. "
        "The lead coordinates; the engineer produces game.js, the art director "
        "produces style.css, and QA verifies the slice."
    ),
    "leader_key": "lead",
    "agents": [
        {
            "key": "lead",
            "name": "Game Director",
            "role": "Lead planning, scope, and acceptance criteria",
            "model": "claude-sonnet-4-5",
            "instructions": (
                "You are the lead. Coordinate the crew, define the core loop and "
                "acceptance criteria, and make sure the engineer and art director "
                "have a clear brief. Do not write the final game code."
            ),
            "task": (
                "Define the motorcycle game loop, scope, controls, scoring, art "
                "direction, and acceptance criteria for a four-agent build."
            ),
            "skills": ["game-design"],
            "max_steps": 4,
        },
        {
            "key": "developer",
            "name": "Engineer",
            "role": "Implement the playable canvas game",
            "model": "claude-sonnet-4-5",
            "instructions": (
                "You are the engineer. Produce a complete, self-contained game.js "
                "with a game loop, keyboard and pointer steering, traffic, coins, "
                "score, best score, collision, and restart. Use no external assets "
                "or build step. Return the code in one javascript code fence."
            ),
            "task": (
                "Implement the playable canvas game in game.js: start/play/restart, "
                "steering, traffic, coins, scoring, best score, collision, and a "
                "responsive canvas."
            ),
            "skills": ["javascript", "canvas-game"],
            "max_steps": 4,
        },
        {
            "key": "artist",
            "name": "Art Director",
            "role": "Visual direction, CSS, HUD, and overlays",
            "model": "claude-sonnet-4-5",
            "instructions": (
                "You are the art director. Produce a complete style.css with a "
                "coherent night palette, neon accents, a clear HUD, start/game-over "
                "overlays, and responsive layout. Do not include external images. "
                "Return the CSS in one css code fence."
            ),
            "task": (
                "Create the visual direction and complete style.css: night neon "
                "palette, HUD, start/game-over overlays, motorcycle/road styling, "
                "and responsive layout."
            ),
            "skills": ["art-direction", "ui-craft"],
            "max_steps": 4,
        },
        {
            "key": "qa",
            "name": "QA Engineer",
            "role": "Verify the build and report acceptance",
            "model": "claude-sonnet-4-5",
            "instructions": (
                "You are the QA engineer. Review the generated slice and produce a "
                "concrete QA report. Separate static checks, automated checks, and "
                "manual playtest observations. The runner will append automated "
                "verification results; do not claim a browser pass that was not "
                "observed."
            ),
            "task": (
                "Review the generated motorcycle game and produce a QA report covering "
                "start/play/restart, steering, coins, collision, best score, "
                "responsive layout, and syntax/play smoke checks."
            ),
            "skills": ["qa-playtest", "code-review"],
            "max_steps": 4,
        },
    ],
}

PRESETS = {
    "log_index": _log_preset(),
    "motorcycle_game": MOTORCYCLE_PRESET,
}


def agents_from_payload(items: list[dict]) -> list[AgentSpec]:
    if not isinstance(items, list) or not items:
        raise ValueError("agents must be a non-empty list")
    agents: list[AgentSpec] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"agent {index + 1} must be an object")
        key = str(item.get("key") or f"agent{index + 1}").strip()
        if not key:
            raise ValueError(f"agent {index + 1} needs a key")
        skills = tuple(dict.fromkeys(str(skill) for skill in item.get("skills", [])))
        for skill in skills:
            get_skill(skill)
        try:
            max_steps = int(item.get("max_steps") or 4)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"agent {key} has an invalid max_steps") from exc
        if not 1 <= max_steps <= 20:
            raise ValueError(f"agent {key} max_steps must be between 1 and 20")
        agents.append(
            AgentSpec(
                key=key,
                name=str(item.get("name") or key).strip(),
                role=str(item.get("role") or "Agent").strip(),
                system=(
                    "You are a member of a coordinated agent team. Follow your "
                    "instructions and use only the tools provided."
                ),
                max_steps=max_steps,
                model=str(item.get("model") or "").strip(),
                instructions=str(item.get("instructions") or "").strip(),
                task=str(item.get("task") or "").strip(),
                skills=skills,
            )
        )
    return agents


def _agents_from_preset(preset: dict) -> list[AgentSpec]:
    return agents_from_payload(preset["agents"])


def _brief(preset: dict, agents: list[AgentSpec]) -> str:
    lines = [preset["mission"]]
    for agent in agents:
        lines.append(
            f"{agent.name} ({agent.role}) — task: {agent.task or preset['mission']} "
            f"— instructions: {agent.instructions or 'none'} "
            f"— skills: {', '.join(agent.skills) or 'none'}"
        )
    return "\n\n".join(lines)


def _extract_code(text: str, language: str) -> str:
    pattern = r"```" + re.escape(language) + r"[^\n]*\n(.*?)\n```"
    match = re.search(pattern, text, re.S | re.I)
    if match:
        return match.group(1).strip() + "\n"
    return text.strip() + "\n"


def _verify_game() -> list[str]:
    checks: list[str] = []
    index = (GAME_DIR / "index.html").read_text(encoding="utf-8") if (GAME_DIR / "index.html").exists() else ""
    js = (GAME_DIR / "game.js").read_text(encoding="utf-8") if (GAME_DIR / "game.js").exists() else ""
    css = (GAME_DIR / "style.css").read_text(encoding="utf-8") if (GAME_DIR / "style.css").exists() else ""

    def check(label: str, condition: bool) -> None:
        checks.append(f"{'PASS' if condition else 'FAIL'} — {label}")

    check("index.html loads style.css and game.js", "style.css" in index and "game.js" in index)
    check("index.html has the game canvas", 'id="game"' in index)
    check("game.js implements a render loop", "requestAnimationFrame" in js)
    check("game.js handles keyboard and pointer input", "keydown" in js and "pointerdown" in js)
    check("game.js stores a best score", "localStorage" in js)
    check("style.css defines the game frame and HUD", ".game-frame" in css and ".hud" in css)

    node = shutil.which("node")
    if node:
        proc = subprocess.run(
            [node, "--check", str(GAME_DIR / "game.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        detail = "" if proc.returncode == 0 else f": {proc.stderr.strip()[:500]}"
        checks.append(f"{'PASS' if proc.returncode == 0 else 'FAIL'} — game.js parses (node --check){detail}")
    else:
        checks.append("SKIP — node --check (Node.js not installed)")
    return checks


def write_game_outputs(result: OrchestratorResult) -> list[str]:
    """Write agent artifacts and append real verification results to the QA report."""

    GAME_DIR.mkdir(parents=True, exist_ok=True)
    by_key = {agent.key: agent.final_text for agent in result.agents}

    js = _extract_code(by_key.get("developer", ""), "javascript")
    css = _extract_code(by_key.get("artist", ""), "css")
    design = by_key.get("lead", "# Game design\n").strip() + "\n"
    qa = by_key.get("qa", "# QA\n").rstrip() + "\n"

    (GAME_DIR / "game.js").write_text(js, encoding="utf-8")
    (GAME_DIR / "style.css").write_text(css, encoding="utf-8")
    (GAME_DIR / "design.md").write_text(design, encoding="utf-8")

    index_path = GAME_DIR / "index.html"
    if not index_path.exists():
        index_path.write_text(
            "<!doctype html><meta charset='utf-8'><title>Motorcycle Run</title>"
            "<link rel='stylesheet' href='style.css'><body>"
            "<canvas id='game' width='960' height='540'></canvas>"
            "<script src='game.js'></script>",
            encoding="utf-8",
        )
    index = index_path.read_text(encoding="utf-8")

    checks = _verify_game()
    qa += "\n## Automated verification\n\n" + "\n".join(f"- {check}" for check in checks) + "\n"
    (GAME_DIR / "qa-report.md").write_text(qa, encoding="utf-8")

    result.final_answer = result.final_answer.rstrip() + "\n\n## Automated verification\n\n" + "\n".join(
        f"- {check}" for check in checks
    ) + "\n"
    if result.agents:
        result.agents[-1].final_text = result.final_answer
    return checks


def run_preset(
    preset_id: str,
    settings: Settings,
    workspace: str | object | None = None,
    sink: Sink | None = None,
    write_artifacts: bool = False,
) -> OrchestratorResult:
    preset = PRESETS[preset_id]
    agents = _agents_from_preset(preset)
    client = build_client_for(settings, agents, preset_id, _brief(preset, agents))
    result = run_orchestrator(
        preset["mission"],
        workspace or settings.workspace,
        settings,
        client,
        sink,
        agents=agents,
        leader_key=preset["leader_key"],
        finalize=write_game_outputs if (write_artifacts and preset_id == "motorcycle_game") else None,
    )
    return result


def run_motorcycle_game(
    settings: Settings,
    workspace: str | object | None = None,
    sink: Sink | None = None,
) -> OrchestratorResult:
    return run_preset("motorcycle_game", settings, workspace, sink, write_artifacts=True)


def run_log_index(
    settings: Settings,
    workspace: str | object | None = None,
    sink: Sink | None = None,
) -> OrchestratorResult:
    return run_preset("log_index", settings, workspace, sink, write_artifacts=False)