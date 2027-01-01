---
name: tool-authoring
description: Add a typed, workspace-scoped tool to Agent-Astral, register it, and verify it in tests and the live UI.
---

# Adding a tool to Agent-Astral

Use this skill when the agent needs a new capability. Keep tools explicit,
small, and safe. A tool should return text so the agent can recover from errors.

## 1. Add the handler

In `agent_astral/tools.py`, add a function that takes plain arguments and returns
`str`. Resolve every filesystem path through `_resolve(self.root, path)` so path
traversal stays inside the workspace. Do not add shell, network, or arbitrary
code execution without a separate security review.

Example shape:

```python
def _count_words(root: Path, path: str) -> str:
    target = _resolve(root, path)
    if not target.is_file():
        raise ToolError(f"not a file: {path}")
    words = len(target.read_text(encoding="utf-8", errors="replace").split())
    return f"{words} words"
```

## 2. Register the spec and handler

Add a `ToolSpec` to `ToolRegistry._specs` and a lambda to `_handlers`. The spec
needs a description, JSON schema, and a risk label (`read` or `compute`). The UI
renders the schema and risk automatically from this registry.

```python
ToolSpec(
    name="count_words",
    description="Count whitespace-separated words in a workspace file.",
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string"}},
        "required": ["path"],
        "additionalProperties": False,
    },
    risk="read",
)
```

## 3. Test it

Add a test in `tests/test_core.py` that covers the happy path, a missing path,
and a path escape if the tool touches the filesystem. Run:

```bash
python3 -m unittest discover -s tests -v
```

## 4. Exercise it in the UI

```bash
python3 -m agent_astral serve --open
```

Run a task that should use the new tool. Check the event stream for `tool.call`
and `tool.result`, and confirm the result is grounded in the tool output rather
than invented. Then update `docs/RESULTS.md` only if the demo output changed.