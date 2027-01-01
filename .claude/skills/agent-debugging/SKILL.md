---
name: agent-debugging
description: Diagnose Agent-Astral runs from the event log when an agent stalls, loops, or returns a weak final answer.
---

# Debugging an Agent-Astral run

Use this skill when a run finishes too early, loops, fails, or produces an
answer that does not follow from the tools.

## 1. Capture a machine-readable run

```bash
python3 -m agent_astral demo --json > /tmp/astral-run.json
```

The JSON includes every event, agent result, final answer, timing, and the mock/live
mode. For a custom task:

```bash
python3 -m agent_astral run "your task" --workspace examples/data --json
```

## 2. Inspect the event sequence

Look at the order of `agent.started`, `tool.call`, `tool.result`, and
`agent.completed` events. A healthy run has:

- one `run.started` before the first agent;
- a `tool.call` followed by a matching `tool.result` for every attempted tool;
- each agent ending with `agent.completed`;
- exactly one `run.completed`.

Quick check:

```bash
python3 - <<'PY'
import json
run = json.load(open("/tmp/astral-run.json"))
print("mode:", "mock" if run["mock"] else "live")
print("agents:", [(a["key"], a["steps"], a["tool_calls"]) for a in run["agents"]])
print("last events:")
for event in run["events"][-8:]:
    print(event["type"], event.get("agent", ""), event.get("tool", ""))
PY
```

## 3. Common causes

- **Missing API key in live mode:** the UI or CLI reports
  `missing ANTHROPIC_API_KEY`. Use the mock or export the key.
- **Unknown tool:** the model asked for a name that is not registered. Add the
  tool or fix the prompt/tool list.
- **Path escape:** a tool returned `ERROR: path escapes the workspace`. The
  workspace boundary is working; correct the path.
- **Max steps:** an agent hit its step limit. Increase that agent's
  `AgentSpec.max_steps` or split the task.
- **Weak final answer:** check whether the reviewer received the prior reports.
  The orchestrator passes prior agent text as context; if a report is empty,
  inspect the upstream agent's final text.

## 4. Change one variable at a time

Re-run with the mock to test orchestration without model noise, then switch to
`live` with `--live` to test the real model. Keep the task and workspace fixed
while comparing. Record the actual outcome in `docs/RESULTS.md`; do not replace
a failed run with an imagined success.