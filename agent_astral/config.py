"""Runtime configuration for Agent-Astral.

The default is a deterministic mock model so the demo works offline and without
an API key. Set ``ANTHROPIC_API_KEY`` (or pass --live) to use the Anthropic
Messages API instead.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = os.environ.get("ASTRA_MODEL", "claude-sonnet-4-5")
DEFAULT_WORKSPACE = Path(__file__).resolve().parent.parent / "examples" / "data"


@dataclass(frozen=True)
class Settings:
    model: str = DEFAULT_MODEL
    workspace: Path = DEFAULT_WORKSPACE
    max_steps: int = 12
    temperature: float = 0.2
    max_tokens: int = 2048
    use_mock: bool | None = None
    api_key: str | None = None
    base_url: str = "https://api.anthropic.com"

    @property
    def resolved_mock(self) -> bool:
        """Return whether to use the offline scripted model."""
        if self.use_mock is not None:
            return self.use_mock
        env_mock = os.environ.get("ASTRA_MOCK", "").lower()
        if env_mock in {"1", "true", "yes", "on"}:
            return True
        env_live = os.environ.get("ASTRA_LIVE", "").lower()
        if env_live in {"1", "true", "yes", "on"}:
            return False
        return not bool(self.api_key or os.environ.get("ANTHROPIC_API_KEY"))

    def key(self) -> str | None:
        return self.api_key or os.environ.get("ANTHROPIC_API_KEY")