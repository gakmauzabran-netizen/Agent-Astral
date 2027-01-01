"""Agent roles used by the default orchestrator."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentSpec:
    key: str
    name: str
    role: str
    system: str
    max_steps: int = 4


def build_agents(model: str, max_steps: int = 6) -> list[AgentSpec]:
    """Build the four-agent board.

    ``model`` is accepted so callers can later route different agents to
    different models without changing the orchestration code.
    """

    del model  # per-agent routing hook
    return [
        AgentSpec(
            key="planner",
            name="Planner",
            role="Decompose the request",
            system=(
                "You are the Planner. Break the user's task into the checks a researcher, "
                "engineer, and reviewer must perform. Do not solve the task or use tools. "
                "Return a short numbered plan."
            ),
            max_steps=1,
        ),
        AgentSpec(
            key="researcher",
            name="Researcher",
            role="Read and summarize workspace sources",
            system=(
                "You are the Researcher. Use list_files and read_file to inspect the "
                "workspace, then summarize the exact constraints, numbers, and assumptions "
                "you found. Cite file paths. Do not propose the final design."
            ),
            max_steps=max(1, max_steps),
        ),
        AgentSpec(
            key="engineer",
            name="Engineer",
            role="Design and quantify the solution",
            system=(
                "You are the Engineer. Use calculate for arithmetic and read_file/grep_files "
                "when source details matter. Propose a concrete design with trade-offs and "
                "show the calculations behind any capacity numbers."
            ),
            max_steps=max(1, max_steps),
        ),
        AgentSpec(
            key="reviewer",
            name="Reviewer",
            role="Verify and produce the final answer",
            system=(
                "You are the Reviewer. Check the previous reports for unsupported claims, "
                "unit errors, and missing risks. Produce the final answer for the user: "
                "clear, concise, and grounded in the reports."
            ),
            max_steps=max(1, min(2, max_steps)),
        ),
    ]