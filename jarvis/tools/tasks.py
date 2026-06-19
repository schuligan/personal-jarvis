"""Task-capture tools backed by the local JSON store."""

from __future__ import annotations

from typing import Any

from ..store import Store
from .base import Tool, ToolResult


class ListTasksTool(Tool):
    name = "list_tasks"
    description = (
        "List open tasks. Call this when the user asks what they need to do, "
        "what's on their list, or what's outstanding. Set include_done=true to "
        "also show completed tasks."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "include_done": {
                "type": "boolean",
                "description": "Include completed tasks. Defaults to false.",
            }
        },
        "required": [],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        include_done = bool(arguments.get("include_done", False))
        tasks = self._store.list_tasks(include_done=include_done)
        if not tasks:
            return ToolResult(content="No open tasks. Inbox zero.")
        lines = [
            f"- [{'x' if t.get('done') else ' '}] {t['title']} ({t['id']})"
            for t in tasks
        ]
        return ToolResult(content="\n".join(lines))


class AddTaskTool(Tool):
    name = "add_task"
    description = (
        "Capture a new task. This is a write action and requires confirmation. "
        "Call this when the user wants to remember to do something later."
    )
    is_write = True
    input_schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "The task to capture."}
        },
        "required": ["title"],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        task = self._store.add_task(title=arguments.get("title", ""))
        return ToolResult(content=f"Captured task {task['title']!r} ({task['id']}).")


class CompleteTaskTool(Tool):
    name = "complete_task"
    description = (
        "Mark a task as done by its id. This is a write action and requires "
        "confirmation. Use list_tasks first to find the id if you don't have it."
    )
    is_write = True
    input_schema = {
        "type": "object",
        "properties": {
            "task_id": {
                "type": "string",
                "description": "The id of the task to complete, e.g. task-0001.",
            }
        },
        "required": ["task_id"],
    }

    def __init__(self, store: Store) -> None:
        self._store = store

    def run(self, arguments: dict[str, Any]) -> ToolResult:
        task = self._store.complete_task(task_id=arguments.get("task_id", ""))
        return ToolResult(content=f"Completed {task['title']!r} ({task['id']}).")
