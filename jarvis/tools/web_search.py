"""Web search tool.

In mock mode (default) it returns canned, clearly-labeled synthetic results so
the demo and tests run fully offline. A real path is stubbed behind the
``JARVIS_ENABLE_WEB_SEARCH`` env flag — left as a clearly-marked integration
point rather than a live external call, to keep the public repo dependency-free
and offline-safe.
"""

from __future__ import annotations

from typing import Any

from ..config import Settings
from .base import Tool, ToolResult

_SYNTHETIC_RESULTS = [
    {
        "title": "Acme Co engineering blog — building resilient agent loops",
        "url": "https://example.com/acme/agent-loops",
        "snippet": "A walkthrough of plan/act/observe loops with step limits "
        "and tool allow-lists. (synthetic sample result)",
    },
    {
        "title": "example.com — Model Context Protocol overview",
        "url": "https://example.com/docs/mcp",
        "snippet": "How tool registries expose name/description/inputSchema to "
        "an LLM. (synthetic sample result)",
    },
    {
        "title": "example.com — designing CLI assistants",
        "url": "https://example.com/articles/cli-assistants",
        "snippet": "Patterns for subcommands, confirmation prompts, and local "
        "state. (synthetic sample result)",
    },
]


class WebSearchTool(Tool):
    name = "web_search"
    description = (
        "Search the web for information the assistant doesn't already have. "
        "Call this for current events, external facts, or reference lookups. In "
        "this demo it returns clearly-labeled synthetic results offline."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query."}
        },
        "required": ["query"],
    }

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        query = (arguments.get("query") or "").strip()
        if not query:
            return ToolResult(content="Error: query must not be empty.", is_error=True)

        if self._settings.allow_real_web_search:
            return self._real_search(query)
        return self._mock_search(query)

    def _mock_search(self, query: str) -> ToolResult:
        header = (
            f"[SYNTHETIC SEARCH — offline mock] top results for {query!r}:"
        )
        lines = [
            f"{i}. {r['title']}\n   {r['url']}\n   {r['snippet']}"
            for i, r in enumerate(_SYNTHETIC_RESULTS, start=1)
        ]
        return ToolResult(content=header + "\n" + "\n".join(lines))

    def _real_search(self, query: str) -> ToolResult:
        """Real-path stub.

        Intentionally not wired to a live provider so the repo stays offline and
        key-free. To make this real, plug a search API client here (read its key
        from the environment) and return the parsed results. We deliberately do
        not perform a network call in this open-source demo.
        """
        return ToolResult(
            content=(
                "[REAL WEB SEARCH ENABLED via JARVIS_ENABLE_WEB_SEARCH] "
                f"would query a live provider for {query!r}. This demo ships "
                "without a bundled provider — wire one in here. Falling back to "
                "no results."
            ),
            is_error=False,
        )
