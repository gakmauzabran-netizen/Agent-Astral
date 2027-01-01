"""A small registry of reusable agent skills.

Skills are named prompts that can be attached to any agent. They are kept out
of the agent loop so a user can compose a crew from the same catalog in the UI,
CLI, and tests.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    description: str
    prompt: str


SKILLS: dict[str, Skill] = {
    "game-design": Skill(
        "game-design",
        "Game design",
        "Shape the core loop, player fantasy, difficulty, and win/loss conditions.",
        "Define a short, readable core loop. State the player fantasy, the primary "
        "decision, the difficulty curve, and the win/loss condition. Prefer a small "
        "complete vertical slice over a long feature list.",
    ),
    "javascript": Skill(
        "javascript",
        "JavaScript",
        "Write maintainable browser JavaScript with clear state and no frameworks.",
        "Use plain JavaScript and modern browser APIs. Keep state explicit, avoid "
        "global side effects where practical, handle errors, and make the code easy "
        "to scan. Use `const`/`let`, small functions, and meaningful names.",
    ),
    "canvas-game": Skill(
        "canvas-game",
        "Canvas game loop",
        "Implement canvas rendering, input, collision, spawning, and a game loop.",
        "Use a single animation loop with delta-time clamping. Separate input, "
        "update, and render where practical. Define collisions explicitly and keep "
        "the canvas responsive without changing game coordinates unexpectedly.",
    ),
    "ui-craft": Skill(
        "ui-craft",
        "UI craft",
        "Create clear visual hierarchy, a coherent palette, and responsive layouts.",
        "Use a restrained palette, strong contrast, readable type, and clear states. "
        "Make primary actions obvious, support keyboard/focus where relevant, and "
        "check the layout at narrow widths.",
    ),
    "art-direction": Skill(
        "art-direction",
        "Art direction",
        "Define a distinctive visual direction with simple shapes and a consistent palette.",
        "Choose a clear palette and limited visual vocabulary. Use shape, contrast, "
        "and motion rather than relying on external assets. Keep the style legible at "
        "small sizes and consistent across HUD, sprite, and background.",
    ),
    "qa-playtest": Skill(
        "qa-playtest",
        "QA and playtesting",
        "Design acceptance checks, run smoke tests, and report concrete outcomes.",
        "Separate requirements, edge cases, and observed results. Include how to "
        "reproduce each issue. Distinguish static checks, automated tests, and "
        "manual playtest notes; do not claim a pass without evidence.",
    ),
    "code-review": Skill(
        "code-review",
        "Code review",
        "Review code for correctness, edge cases, maintainability, and security.",
        "Check the happy path, failure paths, input boundaries, and resource cleanup. "
        "Prioritize concrete defects and suggest the smallest useful fix. Cite file "
        "and function names when possible.",
    ),
}


def get_skill(skill_id: str) -> Skill:
    try:
        return SKILLS[skill_id]
    except KeyError as exc:
        raise ValueError(f"unknown skill: {skill_id}") from exc


def skills_catalog() -> list[dict]:
    return [
        {
            "id": skill.id,
            "name": skill.name,
            "description": skill.description,
        }
        for skill in SKILLS.values()
    ]


def render_skills(skill_ids: tuple[str, ...] | list[str]) -> str:
    blocks = []
    for skill_id in dict.fromkeys(skill_ids):
        skill = get_skill(skill_id)
        blocks.append(f"## {skill.name}\n{skill.prompt}")
    return "\n\n".join(blocks)