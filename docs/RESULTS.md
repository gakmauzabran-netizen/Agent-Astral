# Results

Verified demo output for the offline mock run. The artifact is committed at
[`examples/output/demo-run.json`](../examples/output/demo-run.json); regenerate
it with:

```bash
python3 -m agent_astral demo --json > examples/output/demo-run.json
```

## Summary

| Metric | Value |
| --- | --- |
| Mode | mock (deterministic scripted model) |
| Agents | 4 |
| Tool calls | 5 |
| Events | 24 |
| Mock wall-clock time | 0.001 s |
| Daily volume | 2.7648 TB/day |
| Replicated 180-day volume | 1.493 PB |

The wall-clock value is Python loop overhead for the scripted run. It is **not**
model latency, network latency, or a throughput benchmark. A live Claude run
will be slower and non-deterministic.

## Agent board

| Agent | Steps | Tool calls | Role |
| --- | ---: | ---: | --- |
| Planner | 1 | 0 | Decompose the request |
| Researcher | 4 | 3 | List files, read requirements, read layout |
| Engineer | 3 | 2 | Calculate daily volume, calculate replicated volume, design |
| Reviewer | 1 | 0 | Verify and produce the final answer |

## Tool trail

| Agent | Tool | Input | Output / result |
| --- | --- | --- | --- |
| Researcher | `list_files` | `{"path": "."}` | `layout.md` / `requirements.md` |
| Researcher | `read_file` | `{"path": "requirements.md"}` | 40,000 events/s; 800 bytes; 180 days; 3x; p95 < 250 ms |
| Researcher | `read_file` | `{"path": "layout.md"}` | 2 GB immutable segments; inverted indexes; bloom filters; SQLite metadata; object catalog |
| Engineer | `calculate` | `40000*800*86400/1e12` with unit `TB/day` | `2.7648 TB/day` |
| Engineer | `calculate` | `40000*800*86400*180*3/1e15` with unit `PB` | `1.492992 PB` (displayed as `1.493 PB`) |
| Reviewer | — | — | Final answer from prior reports |

## Final answer

> ## Recommendation
>
> Size the log index for 40,000 events/s at 800 bytes per event. That is
> **2.7648 TB/day**, or **1.493 PB replicated** across 180 days at 3x.
>
> ### Layout
>
> - Write path: batch for 5 seconds, then append immutable 2 GB segments.
> - Read path: per-segment inverted index plus bloom filters; cache hot ranges.
> - Metadata: SQLite on local NVMe; catalog and cold segments in object storage.
> - Failure handling: 3x logical replication plus two segment replicas.
>
> ### Why it fits
>
> Immutable segments make compaction and replication simpler, while per-segment
> indexes keep 7-day range lookups bounded. The 250 ms p95 target is plausible
> for warm caches and narrow ranges, but must be validated with production data.
>
> ### Risks
>
> - Query performance depends on segment count and cache hit rate.
> - Object-storage catalog latency should be cached or co-located.
> - Retention and replication factors must match actual compliance needs.

The full text, including all 24 events, is in
`examples/output/demo-run.json`.

## Crew UI and motorcycle game verification

Verified in the browser with Mock mode against the local preview server:

| Check | Result |
| --- | --- |
| Custom Engineer task/instructions saved after edit | Yes |
| Engineer set as leader, then page reload | Leader `developer`, task/instructions and QA model persisted |
| Edited crew run | 4 agents, leader `developer`, 4/4 done, 0 tool calls (mock text agents) |
| Streamed final answer | Included `Automated verification`; 7 PASS, 0 FAIL |
| Reset crew | Restored leader `lead`, mock mode, default mission/crew |
| Default preset run | 4/4 done, 7 PASS, 0 FAIL |
| `/game/` smoke | Start/restart reached `playing`; capture showed score 72. A longer run reached 112 and ended on a collision, then restart worked |
| Game artifacts | `game.js`, `style.css`, `design.md`, `qa-report.md`; `node --check` passes |

The UI screenshots are [`preview-full.png`](preview-full.png) (stitched top/board/result
sections) and [`motorcycle-game.png`](motorcycle-game.png) (playable frame).

The mock is deterministic and the motorcycle mock reuses the bundled game source
as the Engineer/Artist artifact source, so this proves orchestration, configuration,
and artifact flow — not live model authorship or game difficulty tuning.

## Reproduce

```bash
cd Agent-Astral
python3 -m agent_astral demo
```

Expected shape of the terminal output:

```text
Run <run-id>  •  4 agents  •  5 tool calls  •  0.00s  •  mock
Planner      1 step(s)   0 tool(s)   0.00s
Researcher   4 step(s)   3 tool(s)   0.00s
Engineer     3 step(s)   2 tool(s)   0.00s
Reviewer     1 step(s)   0 tool(s)   0.00s

## Recommendation
...
```

The UUID, timestamps, and sub-second timing vary per run; the agent/tool sequence
and final figures are deterministic for the scripted demo.

## Live mode

This build environment did not have `ANTHROPIC_API_KEY`, so the verified run is
the mock. The Anthropic adapter and live switch are implemented, but a live run
was not executed here. If you run:

```bash
export ANTHROPIC_API_KEY="..."
python3 -m agent_astral demo --live
```

the final answer will depend on the model, prompt, and provider, and may cost
money. Do not treat a live run as a regression test for the mock output.

## Limitations of these numbers

- Mock wall-clock time measures the scripted loop, not model inference.
- The workspace is a two-file illustrative example, not production log data.
- The p95 target and storage design are an example recommendation, not a measured
  benchmark.
- Sequential agent timing excludes any model latency by design in the mock.