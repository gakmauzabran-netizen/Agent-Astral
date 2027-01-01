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
| **Crew control** | Choose a leader, then give every agent its own model, instructions, task, and skills | The leader runs first; the rest execute with the leader's report as context. Skills are injected into each prompt |
| **Motorcycle game preset** | A four-agent build produces `game.js`, `style.css`, `design.md`, and a QA report | You can go from configuration to a playable artifact and inspect the verification trail |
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

# Build the motorcycle game with a director, engineer, art director, and QA
python3 -m agent_astral game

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

## Preview UI and crew control

The UI is a single page served by the standard library; there is no frontend
build step. It shows:

- **Run** — choose a preset (`Log index` or `Motorcycle game`), switch between
  Mock and Live Claude, edit the mission, and choose the leader.
- **Crew** — four editable agent cards. Each card has name/role, model, task,
  instructions, and skill checkboxes. The leader radio (and the Leader select)
  determines who runs first. The leader's report is included as context for the
  other agents. Edits are saved in this browser's `localStorage`; **Reset crew**
  restores the current preset and clears local edits.
- **Active agents** — a live board. Cards show the leader badge, model, skills,
  current action, the active task/instructions, step/tool counts, and tools
  used. Cards move through `idle`, `running`, and `done`.
- **Event stream** — live agent/tool events, including prompts' skills and
  leader status. Newest events are shown first.
- **Result** — the final answer rendered from the run, with a link to the
  playable motorcycle game.

The UI sends a JSON payload to `POST /api/stream` and parses the SSE response.
`POST /api/run` returns the same run as JSON and is used by tests.

Two bundled presets demonstrate the model:

- **Log index** — Planner (leader), Researcher, Engineer, Reviewer. The
  researcher reads the workspace, the engineer calculates `2.7648 TB/day` and
  `1.493 PB`, and the reviewer produces the final recommendation.
- **Motorcycle game** — Game Director (leader), Engineer, Art Director, QA
  Engineer. The engineer produces `game.js`, the art director produces
  `style.css`, the director writes the design brief, and QA appends automated
  verification to `qa-report.md`. The result page links to `/game/` for the
  playable slice.

Screenshots: [`docs/preview-full.png`](docs/preview-full.png) for the crew UI and
[`docs/motorcycle-game.png`](docs/motorcycle-game.png) for the game.

### Try the crew controls

1. Run `python3 -m agent_astral serve --open`.
2. Choose **Motorcycle game (4 agents)** and press **Run crew**.
3. Open **Open playable game** to play the generated slice.
4. Change the leader to **Engineer** and run again; the engineer should be the
   first agent in the event stream and the leader badge.
5. Toggle a skill off in a card and run; the next prompt should no longer include
   that skill's block. (Mock runs are deterministic for the bundled preset, so
   this is easiest to verify in the event/prompt trail or with live mode.)
6. Press **Reset crew**; it should restore the preset leader, mission, mock mode,
   and default crew while keeping the page usable.

The mock mode is intentionally deterministic for the bundled presets. It uses
the bundled motorcycle source as the artifact source for the Engineer/Artist so
the game is always playable and testable; live mode sends the same instructions
and skills to the selected models and lets them author the files.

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

`run_orchestrator` can run the default four-agent board or a custom crew.
When `agents` and `leader_key` are supplied, the leader runs first, followed by
the other agents in their supplied order. Each agent receives the mission plus
its own task, and prior reports are appended as context. The final answer comes
from the last agent in execution order.

### Crew, leader, and skills

`AgentSpec` now carries `model`, `instructions`, `task`, and `skills` in addition
to the role/system prompt. The UI sends these fields per agent; the API validates
the keys and rejects unknown skill IDs. `run_orchestrator` reorders the crew so
the leader is first and passes `is_leader` through events/results.

Skills live in `agent_astral/skills.py` and are injected into the agent's system
prompt as named instructions. The motorcycle preset uses `game-design`,
`javascript`/`canvas-game`, `art-direction`/`ui-craft`, and
`qa-playtest`/`code-review`. In live mode, `RouterClient` routes each agent to
its own model while keeping the single loop/tool interface.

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

The repo includes four project-local skills for Claude Code-style agents:

| Skill | Path | Use it for |
| --- | --- | --- |
| `tool-authoring` | `.claude/skills/tool-authoring/SKILL.md` | Add a typed, workspace-scoped tool, register it, test it, and verify it in the UI |
| `agent-debugging` | `.claude/skills/agent-debugging/SKILL.md` | Inspect `--json` events, diagnose loops/max-step/missing-key failures, and change one variable at a time |
| `release-docs` | `.claude/skills/release-docs/SKILL.md` | Run tests, refresh demo output, check docs against reality, and avoid unverified claims |
| `crew-setup` | `.claude/skills/crew-setup/SKILL.md` | Configure the leader, per-agent models/tasks/instructions/skills, run the preset, and verify the game/artifacts |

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
python3 -m agent_astral game --live
```

Override the model with `--model` or `ASTRA_MODEL`, or edit each crew card's
model in the UI. The default is `claude-sonnet-4-5`; the API adapter sends a
system prompt, tool schemas, and tool results using the standard Messages API
shape. `RouterClient` routes each agent to its selected model. Live runs may
incur provider costs and depend on your account/region. The adapter is
implemented, but the verified runs in this repository use mock; no live API key
was available in the build environment.

For CI or offline use, prefer `--mock` (the default when no key is present) or
set `ASTRA_MOCK=1`. Set `ASTRA_LIVE=1` to force live mode.

## Project layout

```
Agent-Astral/
├── agent_astral/
│   ├── agent.py          single-agent loop and event emission
│   ├── agents.py         AgentSpec + default crew
│   ├── config.py         settings and mock/live resolution
│   ├── demo.py           demo task and client factory
│   ├── llm.py            Anthropic client, router, response types
│   ├── mock.py           deterministic log-index model
│   ├── mock_game.py      deterministic motorcycle-game model
│   ├── orchestrator.py   crew order, leader routing, run result
│   ├── scenarios.py      presets, payload validation, game artifacts
│   ├── skills.py         named agent skills
│   ├── tools.py          workspace-scoped tool registry
│   ├── web.py            stdlib HTTP/SSE preview server
│   └── static/           HTML/CSS/JS preview UI
├── .claude/skills/       project-local Claude Code skills
├── examples/
│   ├── data/              requirements and layout notes used by the demo
│   ├── motorcycle-game/   playable game + design/QA artifacts
│   └── output/demo-run.json captured mock log-index run artifact
├── tests/                 unit, loop, crew, game, and API tests
├── docs/
│   ├── ARCHITECTURE.md    design and extension notes
│   ├── RESULTS.md         measured runs and reproduction steps
│   ├── preview-full.png   crew UI screenshot
│   └── motorcycle-game.png  playable game screenshot
├── Makefile
├── pyproject.toml
└── README.md
```

## Tests and results

```bash
python3 -m unittest discover -s tests -v
```

The suite covers tool path escaping, calculator safety, the single-agent loop,
the default board, leader-first ordering with skill injection, the motorcycle
preset artifacts/verification and streamed verification event, and the HTTP run
API. All 13 tests pass in the verified run.

See [`docs/RESULTS.md`](docs/RESULTS.md) for the captured log-index run (four
agents, five tool calls, 24 events, `2.7648 TB/day` / `1.493 PB`) and the
motorcycle game run (four agents, playable artifacts, all static checks PASS,
browser smoke test with an advancing score). The UI flow was also verified in
browser: a custom Engineer task/instructions and Engineer-as-leader survived a
reload, produced 4/4 done and 7 PASS / 0 FAIL, and Reset restored the default
leader. Mock wall-clock time is loop overhead only — it is not model latency or
a throughput benchmark.

## Limits and honest notes

- The default models are scripted presets, not general language models. They
  prove orchestration, configuration, and artifact flow, not model reasoning
  quality. The motorcycle mock reuses the bundled game source as the
  Engineer/Artist artifact source so the playable slice is deterministic; live
  mode sends the same instructions/skills to the selected models.
- Mock mode supports the bundled presets. Custom crews require live mode (or a
  custom model client).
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