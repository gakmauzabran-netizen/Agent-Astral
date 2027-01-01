"""Model clients.

AnthropicClient talks to the Messages API with urllib (no SDK dependency).
DemoModel is a deterministic scripted client used by the offline demo and tests.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ModelResponse:
    text: str
    tool_calls: tuple[ToolCall, ...] = ()
    input_tokens: int = 0
    output_tokens: int = 0
    raw: Mapping[str, Any] | None = None


class LLMError(RuntimeError):
    """The model provider returned an error."""


class RouterClient:
    """Route each agent to its own model/client while keeping one interface."""

    def __init__(self, clients: dict[str, object], default: object):
        self.clients = clients
        self.default = default

    def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        system: str = "",
        agent_key: str = "",
    ) -> ModelResponse:
        client = self.clients.get(agent_key, self.default)
        return client.complete(  # type: ignore[attr-defined]
            messages,
            tools,
            system=system,
            agent_key=agent_key,
        )


class AnthropicClient:
    """Minimal Anthropic Messages API client."""

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str = "https://api.anthropic.com",
        max_tokens: int = 2048,
        temperature: float = 0.2,
        timeout: float = 60,
    ):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout

    def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Mapping[str, Any]],
        system: str = "",
        agent_key: str = "",
    ) -> ModelResponse:
        del agent_key  # reserved for routing/rate-limit hooks
        if not self.api_key:
            raise LLMError("missing ANTHROPIC_API_KEY for live mode")
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "system": system,
            "tools": list(tools),
            "messages": [dict(message) for message in messages],
        }
        request = urllib.request.Request(
            f"{self.base_url}/v1/messages",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:2000]
            raise LLMError(f"Anthropic API error {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"could not reach Anthropic API: {exc.reason}") from exc
        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            raise LLMError("model returned invalid JSON") from exc

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in data.get("content", []):
            block_type = block.get("type")
            if block_type == "text":
                text_parts.append(block.get("text", ""))
            elif block_type == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=block.get("id", ""),
                        name=block.get("name", ""),
                        arguments=block.get("input") or {},
                    )
                )
        usage = data.get("usage", {})
        return ModelResponse(
            text="".join(text_parts),
            tool_calls=tuple(tool_calls),
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            raw=data,
        )