"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import DEFAULT_MODEL, DEFAULT_WORKSPACE, Settings
from .demo import DEMO_TASK, run_demo
from .scenarios import run_log_index, run_motorcycle_game
from .tools import ToolRegistry


def _settings(args: argparse.Namespace) -> Settings:
    use_mock = None
    if getattr(args, "mock", False):
        use_mock = True
    elif getattr(args, "live", False):
        use_mock = False
    return Settings(
        model=args.model,
        workspace=Path(args.workspace).resolve(),
        max_steps=args.max_steps,
        use_mock=use_mock,
    )


def _print_result(result) -> None:
    mode = "mock" if result.mock else "live"
    print(
        f"Run {result.run_id}  •  {len(result.agents)} agents  •  "
        f"{sum(agent.tool_calls for agent in result.agents)} tool calls  •  "
        f"{result.elapsed_s:.2f}s  •  {mode}  •  leader={result.leader_key}"
    )
    for agent in result.agents:
        skills = f"  [{', '.join(agent.skills)}]" if agent.skills else ""
        print(
            f"  {agent.name:<16} {agent.steps:>2} step(s)  "
            f"{agent.tool_calls:>2} tool(s)  {agent.elapsed_s:>5.2f}s{skills}"
        )
    print("\n" + result.final_answer)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-astral",
        description="Agent-Astral: a transparent, skills-aware multi-agent demo.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common(command: argparse.ArgumentParser) -> None:
        command.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
        command.add_argument("--model", default=DEFAULT_MODEL)
        command.add_argument("--max-steps", type=int, default=12)
        command.add_argument("--json", action="store_true", help="Emit the full run as JSON")

    demo = subparsers.add_parser("demo", help="Run the reproducible log-index demo")
    add_common(demo)
    demo.add_argument("--mock", action="store_true", help="Force the scripted model")
    demo.add_argument("--live", action="store_true", help="Use the Anthropic API")
    demo.add_argument("--task", default=DEMO_TASK)

    game = subparsers.add_parser("game", help="Build the motorcycle game with 4 agents")
    add_common(game)
    game.add_argument("--mock", action="store_true", help="Force the scripted game model")
    game.add_argument("--live", action="store_true", help="Use the Anthropic API")
    game.add_argument(
        "--no-write",
        action="store_true",
        help="Build without writing examples/motorcycle-game artifacts",
    )

    run = subparsers.add_parser("run", help="Run a custom task through the default crew")
    add_common(run)
    run.add_argument("task")
    run.add_argument("--mock", action="store_true")
    run.add_argument("--live", action="store_true")

    tools = subparsers.add_parser("tools", help="List the available tools")
    tools.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))

    serve = subparsers.add_parser("serve", help="Serve the preview UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    serve.add_argument("--open", action="store_true", help="Open the browser after start")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "tools":
        registry = ToolRegistry(args.workspace)
        for spec in registry.specs():
            print(f"{spec['name']:<12} {spec['risk']:<7} {spec['description']}")
        return 0

    if args.command == "serve":
        from .web import serve

        serve(
            host=args.host,
            port=args.port,
            workspace=Path(args.workspace).resolve(),
            open_browser=args.open,
        )
        return 0

    if args.command == "demo":
        settings = _settings(args)
        result = run_log_index(settings, workspace=settings.workspace)
        if args.json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            _print_result(result)
        return 0

    if args.command == "game":
        settings = _settings(args)
        result = run_motorcycle_game(settings, workspace=settings.workspace)
        if args.json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            _print_result(result)
        if not args.no_write:
            print(f"\nGame artifacts written to {Path('examples/motorcycle-game').resolve()}")
        return 0


if __name__ == "__main__":
    sys.exit(main())