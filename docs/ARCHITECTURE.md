# Architecture

Agent-Astral is deliberately small: one orchestration loop, one tool registry,
one optional model adapter, and a stdlib web UI. The goal is to make the path
from user task to final answer inspectable rather than hidden behind a framework.

## Components

```
┌──────────────┐      task / workspace      ┌───────────────┐
│ Browser UI   │ ─────────────────────────> │  HTTP/SSE     │
│ (HTML/JS)    │                            │  server       │
└──────────────┘ <───────────────────────── └───────┬───────┘
       ▲                                            │ event stream
       │ SSE events                                 v
       │                                     ┌───────────────┐
       │                                     │ Orchestrator  │
       │                                     │ 4 agents      │
       │                                     └───────┬───────┘
       │                                             │ model + tools
       │                                             v
       │                                     ┌───────────────┐
       └─────────────────────────────────────│ ToolRegistry  │
                                            │  workspace    │
                                            └───────┬───────┘
                                                    │
                                            ┌───────▼────────┐
                                            │ LLM adapter    │
                                            │ Anthropic / mock│
                                            └────────────────┘
```

### `agent_astral/orchestrator.py`

Owns the run lifecycle: creates a run ID, emits `run.started`, builds a tool
registry for the workspace, runs the leader first followed by the other agents,
passes prior reports as context, and emits `run.completed`. An optional
`finalize` hook runs before the completed event so artifact verification can
update the final answer that the SSE client receives. It returns an
`OrchestratorResult` with agents, events, timing, model, and mock flag.

### `agent_astral/agent.py`

Implements one agent's loop:

1. Build messages: system prompt + user task/context.
2. Call `client.complete(...)`.
3. If text exists, remember it as the current final candidate.
4. If there are tool calls, append an assistant message with text + `tool_use`
   blocks, execute each tool, append a user message with `tool_result` blocks,
   and emit events.
5. Stop when the model returns no tool calls or the step limit is reached.

The loop is model-agnostic: any object with `complete(messages, tools, system,
agent_key)` works. The Anthropic adapter and `DemoModel` both satisfy that
shape. `AgentResult` carries the agent's task/instructions, model, skills, and
leader flag, and the `agent.started` / `agent.completed` events expose the same
metadata so the UI can show what was configured.

### `agent_astral/tools.py`

Defines four explicit tools and a registry bound to a workspace root.

- `list_files` and `read_file` are read-only and path-checked.
- `grep_files` is read-only and regex-based.
- `calculate` is pure arithmetic with an AST whitelist. It rejects imports,
  names, calls, and attributes.

`ToolRegistry.run` catches `ToolError` and unexpected exceptions and returns a
string beginning with `ERROR:`. That keeps the agent loop alive and lets the
model recover or explain the failure instead of crashing the run.

### `agent_astral/llm.py`

`AnthropicClient` uses `urllib.request` to POST to `/v1/messages`. It sends a
system prompt, tool schemas, and the message list, then parses `text` and
`tool_use` blocks plus token usage. HTTP errors are raised as `LLMError` with a
bounded response body.

`DemoModel` is a deterministic scripted client. It returns a tool call for the
researcher's three reads and the engineer's two calculations, then returns
reports and a final answer. It reads numbers from the message history so the
final answer is derived from the same tool outputs the real agents would see.

### `agent_astral/web.py`

A `ThreadingHTTPServer` serves static files and two APIs:

- `GET /api/config` — model, mock flag, workspace, agents, and tool schemas.
- `GET /api/stream?task=...&model=...&mock=auto` — starts a run in a daemon
  thread and streams JSON-encoded events as Server-Sent Events.
- `POST /api/run` — runs the same pipeline and returns the full result as JSON
  (used by tests and scripts).

The server binds `127.0.0.1` by default. It has no authentication; treat it as
a local development preview. The SSE client closes the stream when
`run.completed` or `run.error` arrives.

### `agent_astral/mock.py`

The demo model is intentionally not a language model. It exercises the real
tool loop so the UI and tests can run without an API key. Its final answer
extracts the calculated TB/PB values from the message history, which keeps the
example grounded in the tool outputs.

### `agent_astral/scenarios.py`, `skills.py`, and `mock_game.py`

`scenarios.py` defines the presets, validates agent payloads/skills, writes the
motorcycle artifacts, and runs the built-in verification. `skills.py` is the
named skill registry injected into agent system prompts. `mock_game.py` is the
deterministic four-agent motorcycle model used by the game preset; the mock is
limited to bundled presets rather than answering arbitrary tasks.

## Data flow

1. The user submits a task and optional workspace/model.
2. The UI opens an EventSource to `/api/stream`; the server creates a
   `Settings` object and a client (mock or live).
3. `run_orchestrator` emits `run.started`.
4. For each agent:
   - emit `agent.started`;
   - call the model;
   - for each tool call, emit `tool.call`, run the tool, emit `tool.result`,
     and append the result to the message history;
   - when the model returns text, emit `agent.completed`.
5. After the reviewer, emit `run.completed` with the final answer and totals.
6. The UI updates agent cards and the event log, then renders the result.

The event stream is append-only per run. The UI keeps the newest 60 events for
display; the JSON result retains the full event list.

## Safety model

- All filesystem tools resolve paths against one workspace root and reject
  escape attempts (`..`, absolute paths outside the root).
- No tool executes shell commands, imports modules, or makes network requests.
- `calculate` permits only numeric constants and arithmetic operators, with a
  capped exponent.
- Tool errors are returned as text, not raised into the orchestrator.
- The web server binds localhost by default and has no auth. Do not expose it
  directly to the internet.

These are demo-level safeguards, not a complete security sandbox. If you add
write/execute tools, add explicit authorization, quotas, and isolation.

## Extension points

### Add a tool

1. Add a handler in `agent_astral/tools.py` that returns `str`.
2. Add a `ToolSpec` with a JSON schema and risk label.
3. Register the handler in `ToolRegistry._handlers`.
4. Add unit tests for success, missing input, and path escape if relevant.
5. Run `python3 -m unittest discover -s tests -v`.

The UI reads tool schemas from `/api/config`, so no frontend change is required
for the tool list.

### Add an agent

Add an `AgentSpec` in `agent_astral/agents.py` and append it to the list returned
by `build_agents`. The orchestrator runs the list in order and passes prior
reports as context. Keep the system prompt narrow and define when the agent
should stop.

### Swap the model

Implement `complete(messages, tools, system, agent_key)` and return a
`ModelResponse` with text and/or `ToolCall` objects. Wire it into
`agent_astral/demo.py::build_client` or pass it directly to
`run_orchestrator`. The loop does not care whether the model is hosted, local,
or scripted.

## Testing strategy

- **Tool tests:** reading, listing, path traversal, calculator safety, unknown
  tools/arguments.
- **Loop tests:** a scripted model returns a tool call then a final answer; assert
  the event sequence and result counts.
- **Orchestrator tests:** run the full demo, assert agent order, final figures,
  tool-call totals, and first/last event types.
- **API test:** start the server on an ephemeral port, POST `/api/run`, and
  assert four agents and a non-empty final answer.

Run everything with:

```bash
python3 -m unittest discover -s tests -v
```

## Known limits

- Sequential agents only; no parallel fan-out or shared mutable state.
- Mock model is deterministic and scripted; it is not a model-quality benchmark.
- The web server is local and unauthenticated.
- Live model output is non-deterministic and depends on provider behavior.
- The demo workspace contains two small text files, not a real log dataset.