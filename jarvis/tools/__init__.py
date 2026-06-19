"""MCP-style tool layer: base interface, registry, and concrete tools."""

from __future__ import annotations

from ..config import ALLOWED_TOOLS, Settings
from ..store import Store
from .base import Registry, Tool, ToolResult
from .brief import DailyBriefTool, build_daily_brief
from .calendar import AddEventTool, AddReminderTool, ListEventsTool
from .tasks import AddTaskTool, CompleteTaskTool, ListTasksTool
from .web_search import WebSearchTool

__all__ = [
    "Registry",
    "Tool",
    "ToolResult",
    "build_daily_brief",
    "build_registry",
]


def build_registry(store: Store, settings: Settings) -> Registry:
    """Construct a registry with every tool, wired to the store and settings."""
    registry = Registry(allowed=ALLOWED_TOOLS)
    for tool in (
        ListEventsTool(store),
        AddEventTool(store),
        AddReminderTool(store),
        ListTasksTool(store),
        AddTaskTool(store),
        CompleteTaskTool(store),
        DailyBriefTool(store),
        WebSearchTool(settings),
    ):
        registry.register(tool)
    return registry
