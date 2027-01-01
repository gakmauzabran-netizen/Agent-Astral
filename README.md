# Agent-Astral

**A transparent, inspectable multi-agent demo built around a Claude Code-style
agent loop — with a live preview UI, explicit tools, and Claude Code skills.**

Agent-Astral shows how a small agent can be more than a chat box: a planner
splits the work, a researcher reads workspace files, an engineer runs
calculations, and a reviewer checks the result before it reaches you. Every
step is visible as an event, and the whole demo runs offline with a scripted
model so you can inspect the architecture without spending API credits.

> Independent demo. Not affiliated with Anthropic or the Claude Code team.
> "Claude" and "Claude Code" are referenced as model/product names and style
> inspiration, not as an official integration.

![Agent-Astral preview UI](docs/preview-full.png)

## Why Agent-Astral

| Benefit | What you get | Why it matters |
| --- | --- | --- |
| **Visible orchestration** | Four agent cards with status, step counts, tool use, and a live event stream | You can see who is active, what they called, and where a run stalls — instead of guessing from one final answer |
| **Transparent tool loop** | Model → tool call → tool result → model, with every event recorded | Tool use is debuggable; failures and path errors stay visible to the agent and the operator |
| **Safe by default** | Tools are confined to one workspace; path traversal is blocked; no shell or network tools in the demo | A demo agent cannot accidentally read `/etc/passwd` or run a command just because a prompt asks it to |
| **Claude Code skills** | Project-local skills under `.claude/skills/` for tool authoring, debugging, and release docs | Workflow knowledge is versioned with the code instead of living only in someone's head |
| **Reproducible offline demo** | A deterministic scripted model plus fixture files | You can run, test, and screenshot the whole system without an API key or budget |
| **Real-model path** | Anthropic Messages API adapter with an explicit live/mock switch | The same orchestration can be pointed at Claude when you want real model behavior |
| **Measurable output** | `--json` run artifacts, per-agent timing, event counts, and a results document | Claims are backed by commands and outputs, not hand-written anecdotes |

## Quick start

Requirements: Python 3.11+ and no third-party dependencies for the core demo.

```bash
cd Agent-Astral

# Offline demo: four agents, five tool calls, full final answer
python3 -m agent_astral demo

# Live preview UI at http://127.0.0.1:8000
python3 -m agent_astral serve --open
```

Optional editable install, which also exposes the `agent-astral` command:

```bash
python3 -m pip install -e .
agent-astral demo
```

Run a custom task through the board. The bundled mock is specialized for the
log-index demo, so use live mode for arbitrary tasks:

```bash
export ANTHROPIC_API_KEY="your-key"
python3 -m agent_astral run "Read the workspace and recommend a log index layout." \
  --live --workspace examples/data
```

Without an API key, use `python3 -m agent_astral demo` to exercise the same
pipeline with the scripted demo model.

Emit the complete run as JSON (events, agents, final answer, timing):

```bash
python3 -m agent_astral demo --json > run.json
```

## Preview UI

The UI is a single page served by the standard library; there is no frontend
build step. It shows:

- **Run panel** — task, model, and the registered tool list with risk labels.
- **Active agents** — a four-card board. Cards move through `idle`, `running`,
  and `done`, showing the current tool call and the number of steps/tools used.
- **Event stream** — live `tool.call` / `tool.result` pairs, agent lifecycle
  events, and a final run summary. Newest events are shown first.
- **Result** — the reviewer's final answer rendered from the run.

The stream uses Server-Sent Events (`GET /api/stream`). The same run can be
requested as JSON with `POST /api/run`, which is used by the test suite.

The included screenshot was captured from the mock run. It shows the board at
`4/4 done` and the event stream with the researcher's file reads and the
engineer's two calculations.

## How it works

```
Task / UI
   |
   v
Orchestrator ----------------> builds a fresh workspace tool registry
   |                           Planner -> Researcher -> Engineer -> Reviewer
   |                                      |           |            |
   |                                      v           v            v
   +-------------------------------> model call (Claude API or DemoModel)
                                          |
                                          v
                                 tool calls -> ToolRegistry
                                          |
                                          v
                             events (SSE / JSON) -> UI or --json
```

### Agent loop

`agent_astral/agent.py` implements the loop:

1. Send the system prompt, task, and any prior agent reports to the model.
2. Receive text and/or tool calls.
3. Execute each tool through `ToolRegistry`, append a `tool_result` message, and
   emit a `tool.call` / `tool.result` event.
4. Repeat until the model returns text without tool calls or the agent's step
   limit is reached.
5. Return an `AgentResult` with step/tool counts and elapsed time.

`run_orchestrator` runs the four agents in order, passing prior reports as
context. The reviewer receives the planner, researcher, and engineer output so
the final answer is grounded in the run rather than invented.

### Tools

| Tool | Risk | What it does |
| --- | --- | --- |
| `list_files` | read | List a workspace directory (max 200 entries) |
| `read_file` | read | Read a text file with a character cap (default 8,000) |
| `grep_files` | read | Search files with a regular expression (max 100 matches) |
| `calculate` | compute | Evaluate a numeric expression with a small AST whitelist (no imports, no calls) |

All tools are scoped to the workspace root. `read_file` and `grep_files` reject
paths that escape the root. `calculate` rejects names, function calls, and
attributes; exponentiation is capped. Unknown tools and arguments return a
visible `ERROR:` string rather than crashing the run.

### Events

Every event includes a `run_id` and timestamp. Common types:

| Type | Key fields |
| --- | --- |
| `run.started` | `task`, `model`, `mock` |
| `agent.started` / `agent.completed` | `agent`, `name`, `steps`, `tool_calls` |
| `tool.call` / `tool.result` | `agent`, `tool`, `arguments` / `output` |
| `run.completed` | `final_answer`, `tool_calls`, `agents`, `elapsed_s` |

The UI consumes the stream; the CLI consumes the same object model and can print
or serialize it.

## Claude Code skills

The repo includes three project-local skills for Claude Code-style agents:

| Skill | Path | Use it for |
| --- | --- | --- |
| `tool-authoring` | `.claude/skills/tool-authoring/SKILL.md` | Add a typed, workspace-scoped tool, register it, test it, and verify it in the UI |
| `agent-debugging` | `.claude/skills/agent-debugging/SKILL.md` | Inspect `--json` events, diagnose loops/max-step/missing-key failures, and change one variable at a time |
| `release-docs` | `.claude/skills/release-docs/SKILL.md` | Run tests, refresh demo output, check docs against reality, and avoid unverified claims |

Each skill is a folder containing `SKILL.md` with `name` and `description`
frontmatter. Claude Code can load them as project skills; the files are also
readable as plain documentation. The skills deliberately include a
"claim discipline" section: mock timings are not model latency, and a demo
number must come from a real run.

## Live Claude mode

By default, Agent-Astral uses the offline scripted model so the demo is
deterministic and free. To use the Anthropic Messages API:

```bash
export ANTHROPIC_API_KEY="your-key"
python3 -m agent_astral demo --live
```

Override the model with `--model` or `ASTRA_MODEL`. The default is
`claude-sonnet-4-5`; the API adapter sends a system prompt, tool schemas, and
tool results using the standard Messages API shape. Live runs may incur provider
costs and depend on your account/region. The adapter is implemented, but the
verified demo in this repository uses the mock; no live API key was available in
the build environment.

For CI or offline use, prefer `--mock` (the default when no key is present) or
set `ASTRA_MOCK=1`. Set `ASTRA_LIVE=1` to force live mode.

## Project layout

```
Agent-Astral/
├── agent_astral/
│   ├── agent.py          single-agent loop and event emission
│   ├── agents.py         planner/researcher/engineer/reviewer specs
│   ├── config.py         settings and mock/live resolution
│   ├── demo.py            demo task and client factory
│   ├── llm.py             Anthropic Messages API client + response types
│   ├── mock.py            deterministic scripted model
│   ├── orchestrator.py    four-agent board and run result
│   ├── tools.py           workspace-scoped tool registry
│   ├── web.py             stdlib HTTP/SSE preview server
│   └── static/           HTML/CSS/JS preview UI
├── .claude/skills/        project-local Claude Code skills
├── examples/
│   ├── data/              requirements and layout notes used by the demo
│   └── output/demo-run.json  captured mock run artifact
├── tests/                 unit, loop, orchestrator, and API tests
├── docs/
│   ├── ARCHITECTURE.md    design and extension notes
│   ├── RESULTS.md         measured demo output and reproduction steps
│   └── preview-full.png   desktop preview screenshot
├── Makefile
├── pyproject.toml
└── README.md
```

## Tests and results

```bash
python3 -m unittest discover -s tests -v
```

The suite covers tool path escaping, calculator safety, the single-agent loop,
the four-agent board, the demo numbers, and the HTTP run API. All 8 tests pass
in the verified run.

See [`docs/RESULTS.md`](docs/RESULTS.md) for the captured mock run: four agents,
five tool calls, 24 events, and the final `2.7648 TB/day` / `1.493 PB` figures.
Mock wall-clock time is loop overhead only — it is not model latency or a
throughput benchmark.

## Limits and honest notes

- The default model is a scripted demo specialized for the bundled log-index
  task, not a general language model. It proves the orchestration and UI, not
  model reasoning quality. Use live mode for arbitrary custom tasks.
- The built-in tools are read/compute only. There is no shell, filesystem write,
  network, or arbitrary-code tool in the demo.
- The preview server is intended for localhost. It has no authentication; do not
  expose it publicly without adding auth and hardening.
- Sequential agents are the default for deterministic, easy-to-follow traces.
  Parallel fan-out is an extension, not the current behavior.
- The p95 query target is an example requirement from the demo workspace, not a
  measured storage-system benchmark.
- Live model output is not deterministic and will vary by model, prompt, and
  provider.

## License

MIT. See [LICENSE](LICENSE).