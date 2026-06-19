"""Shared pytest fixtures. Every test runs offline in mock mode."""

from __future__ import annotations

import pytest

from jarvis.config import Settings
from jarvis.store import Store
from jarvis.tools import build_registry


@pytest.fixture(autouse=True)
def _no_real_key(monkeypatch, tmp_path):
    """Guarantee mock mode + an isolated store dir for every test."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))


@pytest.fixture
def store(tmp_path) -> Store:
    return Store(path=tmp_path / "store.json")


@pytest.fixture
def settings() -> Settings:
    return Settings(
        api_key=None,
        model_provider="anthropic",
        model_id="claude-opus-4-8",
        allow_real_web_search=False,
    )


@pytest.fixture
def registry(store, settings):
    return build_registry(store, settings)
