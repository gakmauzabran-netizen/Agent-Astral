"""Deterministic model for the motorcycle-game preset.

The game source is kept in `examples/motorcycle-game/` so the mock, the writer,
and the playable artifact stay in sync. In live mode the real Claude agents
produce the same artifacts from their instructions and skills.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence

from .llm import ModelResponse

GAME_DIR = Path(__file__).resolve().parent.parent / "examples" / "motorcycle-game"


def _read(name: str, fallback: str) -> str:
    try:
        return (GAME_DIR / name).read_text(encoding="utf-8")
    except FileNotFoundError:
        return fallback


DESIGN_TEMPLATE = """# Game design brief

{brief}

## Direction

Make a short, readable endless runner: one road, one motorcycle, traffic,
coins, score, best score, and restart. The player fantasy is quick, slightly
dangerous city commuting. Keep the first playable slice complete rather than
expanding scope.

## Acceptance criteria

- Start, play, and restart all work from the page.
- Steering works with keyboard and pointer/touch.
- Coins increase score; traffic collision ends the run.
- Best score persists locally.
- The game runs without a build step or external assets.
- The QA report records checks and any residual risk.
"""

QA_TEMPLATE = """# QA report — Motorcycle Run

## Scope

Check the playable slice: start/play/restart, steering, coins, collision,
best-score persistence, responsive layout, and script syntax.

## Checklist

- [ ] Start screen appears before the first run.
- [ ] Play starts and hides the start overlay.
- [ ] Keyboard steering stays inside the road.
- [ ] Pointer/touch steering moves toward the pointer.
- [ ] Coins are collectible and add score.
- [ ] Obstacles collide and end the run.
- [ ] Game over shows the final score.
- [ ] Best score persists in localStorage.
- [ ] Restart resets the board and overlays.
- [ ] Layout remains usable on narrow screens.
- [ ] `node --check` passes for game.js.
- [ ] Browser smoke test starts and plays.

The runner appends automated verification results after writing the artifacts.
Do not claim a browser pass that was not observed.
"""


class GameDemoModel:
    def __init__(self, brief: str = ""):
        self.brief = brief
        self.counts: dict[str, int] = {}

    def complete(
        self,
        messages: Sequence[Mapping],
        tools: Sequence[Mapping],
        system: str = "",
        agent_key: str = "",
    ) -> ModelResponse:
        del messages, tools, system
        key = agent_key or "lead"
        step = self.counts.get(key, 0)
        self.counts[key] = step + 1

        if key == "lead":
            brief = self.brief or "Build a playable motorcycle endless-run game."
            return ModelResponse(text=DESIGN_TEMPLATE.format(brief=brief))

        if key == "developer":
            js = _read("game.js", "// game placeholder\n")
            return ModelResponse(text=f"```javascript\n{js.rstrip()}\n```")

        if key == "artist":
            css = _read("style.css", "/* css placeholder */\n")
            return ModelResponse(text=f"```css\n{css.rstrip()}\n```")

        if key == "qa":
            brief = self.brief or "Build a playable motorcycle endless-run game."
            return ModelResponse(text=QA_TEMPLATE)

        return ModelResponse(text=f"{key} completed the assigned task.")