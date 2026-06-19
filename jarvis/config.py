"""Configuration and environment handling for personal-jarvis.

All secrets come from the environment — nothing is hardcoded. When no API key is
present the app degrades to a clearly-labeled deterministic MOCK mode so tests
and demos run fully offline with zero secrets.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# --- Guardrail constants (named, not magic numbers) -------------------------

MAX_AGENT_STEPS = 8
"""Hard ceiling on plan -> act -> observe iterations before the loop gives up."""

MODEL_ID_DEFAULT = "claude-opus-4-8"
MODEL_PROVIDER_DEFAULT = "anthropic"

# Tool allow-list: the agent may only dispatch tools whose names appear here.
ALLOWED_TOOLS: frozenset[str] = frozenset(
    {
        "list_events",
        "add_event",
        "add_reminder",
        "list_tasks",
        "add_task",
        "complete_task",
        "daily_brief",
        "web_search",
    }
)

# Tools that mutate the local store. These require explicit confirmation unless
# the caller has opted into auto-confirm (e.g. non-interactive CLI subcommands
# that already represent a deliberate user action).
WRITE_TOOLS: frozenset[str] = frozenset(
    {"add_event", "add_reminder", "add_task", "complete_task"}
)


def data_dir() -> Path:
    """Return the local data directory, honoring JARVIS_DATA_DIR if set.

    Defaults to ``~/.personal-jarvis``. Created on demand by the store.
    """
    override = os.environ.get("JARVIS_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".personal-jarvis"


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings resolved from the environment."""

    api_key: str | None
    model_provider: str
    model_id: str
    allow_real_web_search: bool

    @property
    def mock_mode(self) -> bool:
        """True when no API key is available — the deterministic offline path."""
        return not self.api_key


def load_settings() -> Settings:
    """Resolve settings from environment variables (immutable result)."""
    api_key = os.environ.get("ANTHROPIC_API_KEY") or None
    return Settings(
        api_key=api_key,
        model_provider=os.environ.get("MODEL_PROVIDER", MODEL_PROVIDER_DEFAULT),
        model_id=os.environ.get("MODEL_ID", MODEL_ID_DEFAULT),
        allow_real_web_search=os.environ.get("JARVIS_ENABLE_WEB_SEARCH", "")
        .strip()
        .lower()
        in {"1", "true", "yes"},
    )
