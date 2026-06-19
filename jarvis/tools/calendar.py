"""Calendar and reminder tools backed by the local JSON store."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..store import Store
from .base import Tool, ToolResult


class ListEventsTool(Tool):
    name = "list_events"
    description = (
        "List calendar events and reminders. Call this when the user asks what's "
        "on their schedule, what's coming up, or what's planned for a given day. "
        "Optionally filter by an ISO date (YYYY-MM-DD); omit to list everything."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "date": {
                "type": "string",
                "description": "ISO date YYYY-MM-DD to filter by, or omit for all.",
            }
        },
        "required": [],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        on_date = arguments.get("date") or None
        events = self._store.list_events(on_date=on_date)
        if not events:
            scope = f" on {on_date}" if on_date else ""
            return ToolResult(content=f"No events found{scope}.")
        lines = [
            f"- {e.get('time') or '--:--'} {e['title']} "
            f"({e.get('kind', 'event')}, {e['date']})"
            for e in events
        ]
        return ToolResult(content="\n".join(lines))


class AddEventTool(Tool):
    name = "add_event"
    description = (
        "Add a calendar event. This is a write action and requires confirmation. "
        "Call this when the user wants to schedule or block time for something."
    )
    is_write = True
    input_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "What the event is."},
            "date": {
                "type": "string",
                "description": "ISO date YYYY-MM-DD. Defaults to today if omitted.",
            },
            "time": {
                "type": "string",
                "description": "24h HH:MM, optional.",
            },
        },
        "required": ["title"],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        title = arguments.get("title", "")
        on_date = arguments.get("date") or date.today().isoformat()
        time = arguments.get("time", "")
        event = self._store.add_event(title=title, on_date=on_date, time=time)
        return ToolResult(
            content=f"Added event {event['title']!r} on {event['date']} "
            f"at {event['time'] or 'unspecified time'} (id {event['id']})."
        )


class AddReminderTool(Tool):
    name = "add_reminder"
    description = (
        "Add a reminder for a specific date. This is a write action and requires "
        "confirmation. Call this when the user wants to be reminded to do "
        "something by a certain day."
    )
    is_write = True
    input_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "What to be reminded of."},
            "date": {
                "type": "string",
                "description": "ISO date YYYY-MM-DD. Defaults to today if omitted.",
            },
            "time": {"type": "string", "description": "24h HH:MM, optional."},
        },
        "required": ["title"],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        title = arguments.get("title", "")
        on_date = arguments.get("date") or date.today().isoformat()
        time = arguments.get("time", "")
        event = self._store.add_event(
            title=title, on_date=on_date, time=time, kind="reminder"
        )
        return ToolResult(
            content=f"Added reminder {event['title']!r} for {event['date']} "
            f"(id {event['id']})."
        )
