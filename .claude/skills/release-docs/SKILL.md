---
name: release-docs
description: Prepare an Agent-Astral release by verifying tests, demo output, docs, and the preview screenshot before publishing.
---

# Preparing an Agent-Astral release

Use this skill before publishing or announcing a change. Do not claim a result
that was not produced by a command in this repository.

## Checklist

1. **Run the tests**

   ```bash
   python3 -m unittest discover -s tests -v
   ```

   All tests must pass. If a test is skipped or flaky, say so instead of hiding it.

2. **Run the demo and capture fresh output**

   ```bash
   python3 -m agent_astral demo --json > examples/output/demo-run.json
   ```

   Confirm the final answer, agent count, tool calls, and mode. The mock run is
   deterministic in its tool sequence, but the UUID and timestamps vary per run.

3. **Check the docs against reality**

   - `README.md` quick-start commands work from a clean checkout.
   - `docs/RESULTS.md` numbers match `examples/output/demo-run.json`.
   - The preview screenshot reflects the current UI (re-capture after UI changes).
   - Any performance or quality claim names its run, mode, and limits.

4. **Check the skills**

   Every `.claude/skills/*/SKILL.md` should have `name` and `description`
   frontmatter and a concrete workflow. Update a skill when a command or file
   path changes.

5. **Commit and publish**

   ```bash
   git status
   git add -A
   git commit -m "Describe the change"
   git push
   ```

   If creating the GitHub repository, use the account and visibility you intend.
   A private repo is a valid default for internal work.

## Claim discipline

- "Works offline" means the mock demo runs without an API key.
- "Live Claude" requires a valid key and may incur provider costs.
- Timings in the mock are loop overhead, not model latency.
- The p95 query target is an example requirement, not a measured benchmark.
- Do not copy numbers from a previous run into new documentation.