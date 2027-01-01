"""Deterministic demo model.

The scripted model exercises the real tool loop: the planner answers, the
researcher lists and reads files, the engineer runs calculations, and the
reviewer composes the final answer. It is not a language model; it exists so
the architecture, UI, and tests are reproducible without an API key.
"""

from __future__ import annotations

import json
import re
from typing import Mapping, Sequence

from .llm import ModelResponse, ToolCall


def _tool_call(index: int, name: str, arguments: dict) -> ModelResponse:
    return ModelResponse(
        text="",
        tool_calls=(ToolCall(id=f"mock-{index}", name=name, arguments=arguments),),
    )


class DemoModel:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    def complete(
        self,
        messages: Sequence[Mapping],
        tools: Sequence[Mapping],
        system: str = "",
        agent_key: str = "",
    ) -> ModelResponse:
        del tools, system  # the script is keyed by agent, not prompt
        key = agent_key or "planner"
        step = self.counts.get(key, 0)
        self.counts[key] = step + 1

        if key == "planner":
            return ModelResponse(
                text=(
                    "1. Read the workspace requirements and layout notes.\n"
                    "2. Extract ingest rate, event size, retention, replication, and query target.\n"
                    "3. Compute daily and replicated storage volume.\n"
                    "4. Propose a segment/index layout and call out risks."
                )
            )

        if key == "researcher":
            if step == 0:
                return _tool_call(1, "list_files", {"path": "."})
            if step == 1:
                return _tool_call(2, "read_file", {"path": "requirements.md"})
            if step == 2:
                return _tool_call(3, "read_file", {"path": "layout.md"})
            return ModelResponse(
                text=(
                    "Requirements: 40,000 events/s, 800 bytes per event, 180-day retention, "
                    "3x replication, and p95 < 250 ms for 7-day range queries. "
                    "Layout notes: 2 GB immutable segments, per-segment inverted indexes and "
                    "bloom filters, SQLite metadata on local NVMe, and a catalog in object storage."
                )
            )

        if key == "engineer":
            if step == 0:
                return _tool_call(
                    4,
                    "calculate",
                    {"expression": "40000*800*86400/1e12", "unit": "TB/day"},
                )
            if step == 1:
                return _tool_call(
                    5,
                    "calculate",
                    {"expression": "40000*800*86400*180*3/1e15", "unit": "PB"},
                )
            tb, pb = self._numbers(messages)
            return ModelResponse(
                text=(
                    "Design the write path around 5-second batches written to immutable "
                    f"2 GB segments. Build a per-segment inverted index and bloom filters, "
                    "cache hot ranges, and keep the catalog in object storage with local "
                    f"NVMe scratch for SQLite metadata. At the stated rate the pipeline moves "
                    f"{tb} TB/day; 3x replication over 180 days gives {pb} PB of logical "
                    "storage. Compact in the background and isolate segment failures with "
                    "two extra replicas."
                )
            )

        if key == "reviewer":
            tb, pb = self._numbers(messages)
            return ModelResponse(
                text=(
                    "## Recommendation\n\n"
                    f"Size the log index for 40,000 events/s at 800 bytes per event. "
                    f"That is **{tb} TB/day**, or **{pb} PB replicated** across 180 days at 3x.\n\n"
                    "### Layout\n\n"
                    "- Write path: batch for 5 seconds, then append immutable 2 GB segments.\n"
                    "- Read path: per-segment inverted index plus bloom filters; cache hot ranges.\n"
                    "- Metadata: SQLite on local NVMe; catalog and cold segments in object storage.\n"
                    "- Failure handling: 3x logical replication plus two segment replicas.\n\n"
                    "### Why it fits\n\n"
                    "Immutable segments make compaction and replication simpler, while per-segment "
                    "indexes keep 7-day range lookups bounded. The 250 ms p95 target is plausible "
                    "for warm caches and narrow ranges, but must be validated with production data.\n\n"
                    "### Risks\n\n"
                    "- Query performance depends on segment count and cache hit rate.\n"
                    "- Object-storage catalog latency should be cached or co-located.\n"
                    "- Retention and replication factors must match actual compliance needs."
                )
            )

        return ModelResponse(text="Unexpected agent key.")

    @staticmethod
    def _numbers(messages: Sequence[Mapping]) -> tuple[str, str]:
        blob = json.dumps(messages, default=str)
        tb_match = re.search(r"(\d+(?:\.\d+)?)\s*TB\b", blob)
        pb_match = re.search(r"(\d+(?:\.\d+)?)\s*PB\b", blob)
        return (
            f"{float(tb_match.group(1)):.4f}" if tb_match else "2.7648",
            f"{float(pb_match.group(1)):.3f}" if pb_match else "1.493",
        )