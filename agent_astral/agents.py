"""Agent roles used by the default orchestrator."""

from __future__ import annotations

from dataclasses import dataclass

from .skills import render_skills


@dataclass(frozen=True)
class AgentSpec:
    key: str
    name: str
    role: str
    system: str
    max_steps: int = 4
    model: str = ""
    instructions: str = ""
    task: str = ""
    skills: tuple[str, ...] = ()

    def system_prompt(self) -> str:
        parts = [self.system]
        if self.instructions:
            parts.append("Instructions:\n" + self.instructions)
        if self.skills:
            parts.append("Skills:\n" + render_skills(self.skills))
        return "\n\n".join(parts)


def build_agents(model: str, max_steps: int = 6) -> list[AgentSpec]:
    """Build the default four-agent log-analysis board."""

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
            model=model,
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
            model=model,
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
            model=model,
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
            model=model,
        ),
    ]