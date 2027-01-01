"""Orchestration: a visible board of Planner, Researcher, Engineer, Reviewer."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Callable

from .agent import AgentResult, run_agent
from .agents import AgentSpec, build_agents
from .config import Settings
from .tools import ToolRegistry


@dataclass
class OrchestratorResult:
    run_id: str
    task: str
    final_answer: str
    agents: list[AgentResult]
    events: list[dict] = field(default_factory=list)
    elapsed_s: float = 0.0
    model: str = ""
    mock: bool = True
    leader_key: str = ""

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "task": self.task,
            "final_answer": self.final_answer,
            "agents": [asdict(agent) for agent in self.agents],
            "events": self.events,
            "elapsed_s": self.elapsed_s,
            "model": self.model,
            "mock": self.mock,
            "leader_key": self.leader_key,
        }


def run_orchestrator(
    task: str,
    workspace: str | object,
    settings: Settings,
    client: object,
    sink=None,
    agents: list[AgentSpec] | tuple[AgentSpec, ...] | None = None,
    leader_key: str | None = None,
    finalize: Callable[["OrchestratorResult"], None] | None = None,
) -> OrchestratorResult:
    """Run a crew, leader first, and emit a complete event stream."""

    sink = sink or (lambda _event: None)
    if agents is None:
        agents = build_agents(settings.model, settings.max_steps)
        leader_key = leader_key or agents[0].key
    else:
        agents = tuple(agents)
        if not agents:
            raise ValueError("at least one agent is required")
        keys = [agent.key for agent in agents]
        if len(set(keys)) != len(keys):
            raise ValueError("agent keys must be unique")
        if leader_key not in keys:
            leader_key = keys[0]

    ordered = [next(agent for agent in agents if agent.key == leader_key)]
    ordered.extend(agent for agent in agents if agent.key != leader_key)

    run_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    events: list[dict] = []

    def emit(event: dict) -> None:
        payload = {"run_id": run_id, "ts": round(time.time(), 3), **event}
        events.append(payload)
        sink(payload)

    emit(
        {
            "type": "run.started",
            "task": task,
            "model": settings.model,
            "mock": settings.resolved_mock,
            "leader_key": leader_key,
            "agent_count": len(ordered),
        }
    )

    registry = ToolRegistry(workspace)
    results: list[AgentResult] = []

    for spec in ordered:
        agent_task = spec.task or task
        if spec.task and spec.task != task:
            user_task = f"Mission:\n{task}\n\nYour task:\n{spec.task}"
        else:
            user_task = agent_task
        context = "\n\n".join(f"## {result.name}\n{result.final_text}" for result in results)
        result = run_agent(
            spec,
            user_task,
            context,
            registry,
            client,
            settings,
            emit,
            is_leader=(spec.key == leader_key),
        )
        results.append(result)
        emit({"type": "agent.final", "agent": result.key, "summary": result.final_text[:1500]})

    elapsed = round(time.perf_counter() - started, 3)
    final_result = OrchestratorResult(
        run_id=run_id,
        task=task,
        final_answer=results[-1].final_text,
        agents=results,
        events=events,
        elapsed_s=elapsed,
        model=settings.model,
        mock=settings.resolved_mock,
        leader_key=leader_key,
    )
    if finalize is not None:
        finalize(final_result)
    emit(
        {
            "type": "run.completed",
            "final_answer": final_result.final_answer,
            "tool_calls": sum(result.tool_calls for result in results),
            "agents": len(results),
            "elapsed_s": elapsed,
            "leader_key": leader_key,
        }
    )
    return final_result