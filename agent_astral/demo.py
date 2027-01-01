"""Demo task and client construction."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .agents import AgentSpec, build_agents
from .llm import AnthropicClient
from .mock import DemoModel
from .orchestrator import OrchestratorResult, run_orchestrator

DEMO_TASK = (
    "Size a replicated log index for a 40,000 events/s pipeline and propose a "
    "storage layout that keeps 7-day range queries under 250 ms p95."
)

Sink = Callable[[dict], None]


def build_client(settings: Settings) -> object:
    if settings.resolved_mock:
        return DemoModel()
    return AnthropicClient(
        model=settings.model,
        api_key=settings.key(),
        base_url=settings.base_url,
        max_tokens=settings.max_tokens,
        temperature=settings.temperature,
    )


def build_client_for(
    settings: Settings,
    agents: list[AgentSpec],
    preset_id: str,
    brief: str = "",
) -> object:
    from .llm import AnthropicClient, RouterClient
    from .mock_game import GameDemoModel

    if settings.resolved_mock:
        if preset_id == "motorcycle_game":
            return GameDemoModel(brief)
        if preset_id == "log_index":
            return DemoModel()
        raise ValueError("mock mode supports the bundled presets only")

    clients = {
        agent.key: AnthropicClient(
            model=agent.model or settings.model,
            api_key=settings.key(),
            base_url=settings.base_url,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
        )
        for agent in agents
    }
    default = next(iter(clients.values()), None)
    if default is None:
        default = AnthropicClient(
            model=settings.model,
            api_key=settings.key(),
            base_url=settings.base_url,
            max_tokens=settings.max_tokens,
            temperature=settings.temperature,
        )
    return RouterClient(clients, default)


def run_demo(
    settings: Settings | None = None,
    task: str = DEMO_TASK,
    workspace: str | Path | None = None,
    sink: Sink | None = None,
) -> OrchestratorResult:
    settings = settings or Settings(workspace=Path(workspace or DEFAULT_WORKSPACE))
    if workspace is not None:
        settings = Settings(
            model=settings.model,
            workspace=Path(workspace).resolve(),
            max_steps=settings.max_steps,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
            use_mock=settings.use_mock,
            api_key=settings.api_key,
            base_url=settings.base_url,
        )
    return run_orchestrator(task, settings.workspace, settings, build_client(settings), sink)