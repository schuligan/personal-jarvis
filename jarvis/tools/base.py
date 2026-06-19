"""Base Tool interface and the MCP-style registry / dispatcher.

Each tool exposes a name, a human description, and a JSON Schema for its inputs
— the same triple an MCP server advertises for every tool it hosts. The
``Registry`` collects tools, renders them in the shape the Anthropic Messages
API expects (``tools=[...]``), and dispatches a tool call by name with an
allow-list guardrail.

Mapping to a real MCP server
----------------------------
An MCP server responds to ``tools/list`` with ``{name, description,
inputSchema}`` per tool and to ``tools/call`` with ``{name, arguments}``. This
``Tool`` ABC mirrors that contract one-to-one: ``to_mcp_schema()`` is the
``tools/list`` entry and ``run(arguments)`` is the ``tools/call`` handler. To
expose these over MCP you would wrap the same objects in an MCP server's
request handlers — no tool logic would change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolResult:
    """Outcome of a single tool invocation.

    ``content`` is always a string (what the model observes). ``is_error``
    lets the agent loop surface failures without crashing.
    """

    content: str
    is_error: bool = False


class Tool(ABC):
    """Abstract base class for an MCP-style tool."""

    #: Unique tool name (snake_case), used for dispatch and in the allow-list.
    name: str = ""
    #: Human + model-facing description. Be prescriptive about *when* to call.
    description: str = ""
    #: JSON Schema describing the tool's input object.
    input_schema: dict[str, Any] = {}
    #: Whether this tool mutates the store (gated behind confirmation).
    is_write: bool = False

    @abstractmethod
    def run(self, arguments: dict[str, Any]) -> ToolResult:
        """Execute the tool with validated arguments and return a result."""
        raise NotImplementedError

    def to_anthropic_schema(self) -> dict[str, Any]:
        """Render this tool in the shape the Messages API expects."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    def to_mcp_schema(self) -> dict[str, Any]:
        """Render this tool as an MCP ``tools/list`` entry (inputSchema)."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


class Registry:
    """Collects tools and dispatches calls against an allow-list."""

    def __init__(self, allowed: frozenset[str]) -> None:
        self._tools: dict[str, Tool] = {}
        self._allowed = allowed

    def register(self, tool: Tool) -> None:
        if not tool.name:
            raise ValueError("tool must define a non-empty name")
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool name {tool.name!r}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        return self._tools[name]

    def names(self) -> list[str]:
        return sorted(self._tools)

    def anthropic_tools(self) -> list[dict[str, Any]]:
        """Tool schemas for the Messages API, allow-listed and sorted."""
        return [
            self._tools[name].to_anthropic_schema()
            for name in self.names()
            if name in self._allowed
        ]

    def is_write(self, name: str) -> bool:
        return name in self._tools and self._tools[name].is_write

    def dispatch(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        """Execute a tool by name with guardrails and error containment."""
        if name not in self._allowed:
            return ToolResult(
                content=f"Tool {name!r} is not on the allow-list.", is_error=True
            )
        if name not in self._tools:
            return ToolResult(content=f"Unknown tool {name!r}.", is_error=True)
        try:
            return self._tools[name].run(arguments or {})
        except (ValueError, KeyError) as exc:
            # Validation / lookup errors are user-facing, not crashes.
            return ToolResult(content=f"Error: {exc}", is_error=True)
