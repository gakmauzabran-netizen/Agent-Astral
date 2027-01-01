"""The single-agent loop: model -> tool calls -> model, with event reporting."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Sequence

from .agents import AgentSpec
from .config import Settings
from .llm import ModelResponse
from .tools import ToolRegistry


@dataclass
class AgentResult:
    key: str
    name: str
    steps: int
    tool_calls: int
    final_text: str
    elapsed_s: float
    model: str = ""
    skills: tuple[str, ...] = ()
    task: str = ""
    instructions: str = ""
    is_leader: bool = False


Sink = Callable[[dict], None]


def run_agent(
    spec: AgentSpec,
    task: str,
    context: str,
    registry: ToolRegistry,
    client: object,
    settings: Settings,
    sink: Sink,
    is_leader: bool = False,
) -> AgentResult:
    """Run one agent and emit lifecycle/tool events to *sink*."""

    system = spec.system_prompt()
    user_content = f"Task:\n{task}"
    if context:
        user_content += f"\n\nPrevious agent reports:\n{context}"
    messages: list[dict] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_content},
    ]

    sink(
        {
            "type": "agent.started",
            "agent": spec.key,
            "name": spec.name,
            "model": spec.model or settings.model,
            "max_steps": spec.max_steps,
            "task": spec.task,
            "instructions": spec.instructions,
            "skills": list(spec.skills),
            "is_leader": is_leader,
        }
    )

    steps = 0
    calls = 0
    final_text = ""
    started = time.perf_counter()

    for step in range(1, spec.max_steps + 1):
        steps = step
        response = client.complete(  # type: ignore[attr-defined]
            messages,
            registry.specs(),
            system=system,
            agent_key=spec.key,
        )
        if response.text:
            final_text = response.text
        if not response.tool_calls:
            break

        assistant_content: list[dict] = []
        if response.text:
            assistant_content.append({"type": "text", "text": response.text})
        for call in response.tool_calls:
            assistant_content.append(
                {
                    "type": "tool_use",
                    "id": call.id,
                    "name": call.name,
                    "input": call.arguments,
                }
            )
        messages.append({"role": "assistant", "content": assistant_content})

        for call in response.tool_calls:
            calls += 1
            sink(
                {
                    "type": "tool.call",
                    "agent": spec.key,
                    "tool": call.name,
                    "arguments": call.arguments,
                    "step": step,
                }
            )
            output = registry.run(call.name, call.arguments)
            sink(
                {
                    "type": "tool.result",
                    "agent": spec.key,
                    "tool": call.name,
                    "output": output,
                    "step": step,
                }
            )
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": call.id,
                            "content": output,
                        }
                    ],
                }
            )
    else:
        if not final_text:
            final_text = f"Agent {spec.name} reached the {spec.max_steps}-step limit without a final answer."

    sink(
        {
            "type": "agent.completed",
            "agent": spec.key,
            "name": spec.name,
            "steps": steps,
            "tool_calls": calls,
            "model": spec.model or settings.model,
            "skills": list(spec.skills),
            "instructions": spec.instructions,
            "is_leader": is_leader,
        }
    )
    return AgentResult(
        key=spec.key,
        name=spec.name,
        steps=steps,
        tool_calls=calls,
        final_text=final_text,
        elapsed_s=round(time.perf_counter() - started, 3),
        model=spec.model or settings.model,
        skills=spec.skills,
        task=spec.task,
        instructions=spec.instructions,
        is_leader=is_leader,
    )