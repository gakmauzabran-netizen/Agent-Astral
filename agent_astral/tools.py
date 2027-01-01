"""Tool definitions and a workspace-scoped registry.

Every tool is explicit, schema-validated by the model layer, and confined to a
single workspace root. Tools return text so failures are visible to the agent
instead of aborting the whole run.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

MAX_OUTPUT = 20_000
MAX_PATH_DEPTH = 64


class ToolError(Exception):
    """A user-facing tool error."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    risk: str

    def as_api(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "risk": self.risk,
        }


def _resolve(root: Path, value: str) -> Path:
    if value is None:
        raise ToolError("path is required")
    candidate = (root / value).resolve()
    if candidate != root and root not in candidate.parents:
        raise ToolError(f"path escapes the workspace: {value}")
    depth = len(candidate.parts)
    if depth > MAX_PATH_DEPTH:
        raise ToolError("path is too deep")
    return candidate


def _list_files(root: Path, path: str = ".") -> str:
    target = _resolve(root, path)
    if not target.exists():
        raise ToolError(f"not found: {path}")
    if not target.is_dir():
        raise ToolError(f"not a directory: {path}")
    entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    lines = [f"{p.name}/" if p.is_dir() else p.name for p in entries[:200]]
    hidden = sum(1 for p in entries if p.name.startswith("."))
    if hidden:
        lines.append(f"... {hidden} hidden entries not listed")
    if len(entries) > 200:
        lines.append("... output truncated at 200 entries")
    return "\n".join(lines) if lines else "(empty directory)"


def _read_file(root: Path, path: str, max_chars: int = 8000) -> str:
    target = _resolve(root, path)
    if not target.exists():
        raise ToolError(f"not found: {path}")
    if not target.is_file():
        raise ToolError(f"not a file: {path}")
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ToolError(f"cannot read {path}: {exc}") from exc
    limit = max(1, min(int(max_chars), 100_000))
    if len(text) > limit:
        return text[:limit] + f"\n\n... [truncated {len(text) - limit} chars]"
    return text


def _grep_files(root: Path, pattern: str, path: str = ".") -> str:
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        raise ToolError(f"invalid regular expression: {exc}") from exc
    target = _resolve(root, path)
    if not target.exists():
        raise ToolError(f"not found: {path}")
    files = [target] if target.is_file() else sorted(
        p for p in target.rglob("*") if p.is_file() and ".git" not in p.parts
    )
    matches: list[str] = []
    for file in files[:200]:
        resolved = file.resolve()
        if resolved != root and root not in resolved.parents:
            continue
        try:
            lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, start=1):
            if regex.search(line):
                relative = file.relative_to(root)
                matches.append(f"{relative}:{number}: {line}")
                if len(matches) >= 100:
                    return "\n".join(matches) + "\n... [truncated]"
    return "\n".join(matches) if matches else "(no matches)"


_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.Mod,
    ast.UAdd,
    ast.USub,
)


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ToolError("only numeric constants are allowed")
        return node.value
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ToolError("division by zero")
            return left / right
        if isinstance(node.op, ast.Pow):
            if abs(right) > 100:
                raise ToolError("exponent is too large")
            return left**right
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise ToolError("modulo by zero")
            return left % right
        raise ToolError("unsupported operator")
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand)
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
    raise ToolError("unsupported expression")


def _calculate(root: Path, expression: str, unit: str = "") -> str:
    del root  # pure computation, no filesystem access
    if not expression or len(expression) > 200:
        raise ToolError("expression must be 1-200 characters")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ToolError(f"invalid expression: {exc.msg}") from exc
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise ToolError(f"unsupported syntax: {type(node).__name__}")
    value = _eval_node(tree)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int):
        rendered = f"{value:,}"
    else:
        rendered = f"{value:,.6f}".rstrip("0").rstrip(".")
    return f"{rendered} {unit}" if unit else rendered


class ToolRegistry:
    """A small registry of named tools bound to one workspace."""

    def __init__(self, workspace: str | Path):
        self.root = Path(workspace).resolve()
        self._specs = (
            ToolSpec(
                name="list_files",
                description="List entries in a workspace directory.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Directory relative to the workspace (default: .).",
                        }
                    },
                    "required": [],
                    "additionalProperties": False,
                },
                risk="read",
            ),
            ToolSpec(
                name="read_file",
                description="Read a text file from the workspace.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "File relative to the workspace."},
                        "max_chars": {
                            "type": "integer",
                            "description": "Maximum characters to return (default: 8000).",
                        },
                    },
                    "required": ["path"],
                    "additionalProperties": False,
                },
                risk="read",
            ),
            ToolSpec(
                name="grep_files",
                description="Search workspace files with a regular expression.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string", "description": "Regular expression to search for."},
                        "path": {"type": "string", "description": "File or directory to search (default: .)."},
                    },
                    "required": ["pattern"],
                    "additionalProperties": False,
                },
                risk="read",
            ),
            ToolSpec(
                name="calculate",
                description="Evaluate a numeric expression (arithmetic only, no code).",
                input_schema={
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string", "description": "Arithmetic expression."},
                        "unit": {"type": "string", "description": "Optional unit appended to the result."},
                    },
                    "required": ["expression"],
                    "additionalProperties": False,
                },
                risk="compute",
            ),
        )
        self._handlers: dict[str, Callable[..., str]] = {
            "list_files": lambda path=".": _list_files(self.root, path),
            "read_file": lambda path, max_chars=8000: _read_file(self.root, path, max_chars),
            "grep_files": lambda pattern, path=".": _grep_files(self.root, pattern, path),
            "calculate": lambda expression, unit="": _calculate(self.root, expression, unit),
        }

    def specs(self) -> list[dict[str, Any]]:
        return [spec.as_api() for spec in self._specs]

    def run(self, name: str, arguments: dict[str, Any]) -> str:
        spec = next((item for item in self._specs if item.name == name), None)
        if spec is None:
            return f"ERROR: unknown tool: {name}"
        allowed = set(spec.input_schema.get("properties", {}))
        unknown = set(arguments) - allowed
        if unknown:
            return f"ERROR: unknown argument(s) for {name}: {', '.join(sorted(unknown))}"
        try:
            output = self._handlers[name](**arguments)
        except ToolError as exc:
            return f"ERROR: {exc}"
        except Exception as exc:  # pragma: no cover - defensive boundary
            return f"ERROR: {type(exc).__name__}: {exc}"
        if len(output) > MAX_OUTPUT:
            output = output[:MAX_OUTPUT] + "\n... [truncated]"
        return output