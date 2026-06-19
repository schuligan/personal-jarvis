"""Daily brief tool — synthesizes today's calendar + open tasks into a summary."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..store import Store
from .base import Tool, ToolResult


def build_daily_brief(store: Store, on_date: str | None = None) -> str:
    """Pure function that renders the daily brief text from the store.

    Kept separate from the Tool wrapper so it can be unit-tested directly and
    reused by the ``jarvis brief`` CLI subcommand without the agent loop.
    """
    today = on_date or date.today().isoformat()
    events = store.list_events(on_date=today)
    tasks = store.list_tasks(include_done=False)

    parts: list[str] = [f"Daily brief for {today}", "=" * 32]

    appts = [e for e in events if e.get("kind") == "event"]
    reminders = [e for e in events if e.get("kind") == "reminder"]

    parts.append(f"\nSchedule ({len(appts)} event(s)):")
    if appts:
        parts.extend(
            f"  {e.get('time') or '--:--'}  {e['title']}" for e in appts
        )
    else:
        parts.append("  (nothing scheduled)")

    parts.append(f"\nReminders ({len(reminders)}):")
    if reminders:
        parts.extend(f"  - {e['title']}" for e in reminders)
    else:
        parts.append("  (none)")

    parts.append(f"\nOpen tasks ({len(tasks)}):")
    if tasks:
        parts.extend(f"  - {t['title']}" for t in tasks)
    else:
        parts.append("  (all clear)")

    headline = (
        f"\nYou have {len(appts)} event(s), {len(reminders)} reminder(s), "
        f"and {len(tasks)} open task(s) today."
    )
    parts.append(headline)
    return "\n".join(parts)


class DailyBriefTool(Tool):
    name = "daily_brief"
    description = (
        "Produce a synthesized summary of today's calendar events, reminders, "
        "and open tasks. Call this when the user asks for their daily brief, a "
        "summary of their day, or 'what does my day look like'."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "date": {
                "type": "string",
                "description": "ISO date YYYY-MM-DD. Defaults to today.",
            }
        },
        "required": [],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        return ToolResult(
            content=build_daily_brief(self._store, on_date=arguments.get("date"))
        )
