"""Orchestration: a visible board of Planner, Researcher, Engineer, Reviewer."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field

from .agent import AgentResult, run_agent
from .agents import build_agents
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
        }


def run_orchestrator(
    task: str,
    workspace: str | object,
    settings: Settings,
    client: object,
    sink=None,
) -> OrchestratorResult:
    """Run all agents in order and emit a complete event stream."""

    sink = sink or (lambda _event: None)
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
        }
    )

    registry = ToolRegistry(workspace)
    results: list[AgentResult] = []

    for spec in build_agents(settings.model, settings.max_steps):
        context = "\n\n".join(f"## {result.name}\n{result.final_text}" for result in results)
        result = run_agent(spec, task, context, registry, client, settings, emit)
        results.append(result)
        emit({"type": "agent.final", "agent": result.key, "summary": result.final_text[:1500]})

    elapsed = round(time.perf_counter() - started, 3)
    emit(
        {
            "type": "run.completed",
            "final_answer": results[-1].final_text,
            "tool_calls": sum(result.tool_calls for result in results),
            "agents": len(results),
            "elapsed_s": elapsed,
        }
    )

    return OrchestratorResult(
        run_id=run_id,
        task=task,
        final_answer=results[-1].final_text,
        agents=results,
        events=events,
        elapsed_s=elapsed,
        model=settings.model,
        mock=settings.resolved_mock,
    )