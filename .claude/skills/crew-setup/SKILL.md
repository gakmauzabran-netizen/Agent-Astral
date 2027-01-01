---
name: crew-setup
description: Configure a four-agent crew with a leader, per-agent models/instructions/tasks/skills, and verify the run and any generated artifact.
---

# Configuring an Agent-Astral crew

Use this skill when the user wants to choose who leads, what each agent does,
which model it uses, and which skills shape its work.

## 1. Load a preset

In the UI, choose **Motorcycle game (4 agents)** or **Log index (4 agents)**.
The preset fills the mission, leader, and four crew cards.

For a scripted run, keep **Mock (offline)**. For real model behavior, choose
**Live Claude** and provide `ANTHROPIC_API_KEY`; each card's model is sent to the
router.

## 2. Configure the crew

For each agent card:

- **Name / role** — labels shown in the active-agent board.
- **Model** — used in live mode by `RouterClient`; mock runs use the preset's
  deterministic model.
- **Task** — the agent-specific job. If empty, the mission is used.
- **Instructions** — extra system-prompt guidance for that agent.
- **Skills** — named prompt blocks from `agent_astral/skills.py`. Unknown skills
  are rejected by the API.

Choose exactly one leader. The leader runs first, and its report is included in
the next agents' context. The final answer comes from the last agent executed.

## 3. Run and verify

For the motorcycle preset:

```bash
python3 -m agent_astral game --mock
```

Check:

- `lead` runs first in the event stream.
- The Engineer emits `game.js`, the Art Director emits `style.css`, and QA writes
  `qa-report.md`.
- `qa-report.md` contains `PASS` checks and no `FAIL —`.
- `node --check examples/motorcycle-game/game.js` passes.
- `/game/` loads, the start screen appears, and starting advances the score.

For a custom crew, inspect the JSON event trail or use live mode; the mock is
limited to the bundled presets.

## 4. Update evidence

If the game or UI changed, re-run the browser smoke test and refresh
`docs/preview-full.png` / `docs/motorcycle-game.png`. Update `docs/RESULTS.md`
with the actual mode, counts, and checks. Do not copy a previous run's score or
timing into a new result.