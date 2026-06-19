"""Local JSON-backed store for calendar events, reminders, and tasks.

This is the synthetic "database" that backs every tool. It is intentionally a
single flat JSON file so a stranger can clone the repo, run the demo, and
inspect exactly what changed. All sample data is synthetic.

The store follows immutable update patterns: reads return copies, and writes
produce a new in-memory document that is then persisted, rather than mutating
shared dicts in place.
"""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .config import data_dir

STORE_FILENAME = "store.json"


def _today_iso() -> str:
    return date.today().isoformat()


def _seed_document() -> dict[str, Any]:
    """Return a fresh synthetic dataset anchored to *today* so the demo is live.

    All names/companies are fictional generic placeholders (Alex, Jordan, Sam,
    Acme Co) per the public-repo guardrails.
    """
    today = _today_iso()
    return {
        "events": [
            {
                "id": "evt-0001",
                "title": "Standup with the platform team",
                "date": today,
                "time": "09:30",
                "kind": "event",
            },
            {
                "id": "evt-0002",
                "title": "1:1 with Alex",
                "date": today,
                "time": "14:00",
                "kind": "event",
            },
            {
                "id": "evt-0003",
                "title": "Submit Acme Co integration proposal",
                "date": today,
                "time": "17:00",
                "kind": "reminder",
            },
        ],
        "tasks": [
            {
                "id": "task-0001",
                "title": "Draft Q3 roadmap outline",
                "done": False,
                "created": today,
            },
            {
                "id": "task-0002",
                "title": "Review Jordan's pull request",
                "done": False,
                "created": today,
            },
            {
                "id": "task-0003",
                "title": "Book travel for the Sam offsite",
                "done": True,
                "created": today,
            },
        ],
    }


class Store:
    """A tiny JSON document store. One file, two collections: events, tasks."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (data_dir() / STORE_FILENAME)
        self._doc: dict[str, Any] = self._load()

    # --- persistence --------------------------------------------------------

    def _load(self) -> dict[str, Any]:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:  # corrupt/unreadable
                raise RuntimeError(
                    f"Could not read store at {self._path}: {exc}"
                ) from exc
        return _seed_document()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(self._doc, indent=2, sort_keys=True), encoding="utf-8"
        )

    # --- events / reminders -------------------------------------------------

    def list_events(self, on_date: str | None = None) -> list[dict[str, Any]]:
        events = deepcopy(self._doc["events"])
        if on_date:
            events = [e for e in events if e.get("date") == on_date]
        return sorted(events, key=lambda e: (e.get("date", ""), e.get("time", "")))

    def add_event(
        self, title: str, on_date: str, time: str = "", kind: str = "event"
    ) -> dict[str, Any]:
        if not title.strip():
            raise ValueError("event title must not be empty")
        _validate_date(on_date)
        new_event = {
            "id": f"evt-{uuid.uuid4().hex[:8]}",
            "title": title.strip(),
            "date": on_date,
            "time": time.strip(),
            "kind": kind,
        }
        self._doc = {
            **self._doc,
            "events": [*self._doc["events"], new_event],
        }
        self._save()
        return deepcopy(new_event)

    # --- tasks --------------------------------------------------------------

    def list_tasks(self, include_done: bool = False) -> list[dict[str, Any]]:
        tasks = deepcopy(self._doc["tasks"])
        if not include_done:
            tasks = [t for t in tasks if not t.get("done")]
        return tasks

    def add_task(self, title: str) -> dict[str, Any]:
        if not title.strip():
            raise ValueError("task title must not be empty")
        new_task = {
            "id": f"task-{uuid.uuid4().hex[:8]}",
            "title": title.strip(),
            "done": False,
            "created": _today_iso(),
        }
        self._doc = {**self._doc, "tasks": [*self._doc["tasks"], new_task]}
        self._save()
        return deepcopy(new_task)

    def complete_task(self, task_id: str) -> dict[str, Any]:
        found: dict[str, Any] | None = None
        new_tasks: list[dict[str, Any]] = []
        for task in self._doc["tasks"]:
            if task["id"] == task_id:
                found = {**task, "done": True}
                new_tasks.append(found)
            else:
                new_tasks.append(task)
        if found is None:
            raise KeyError(f"no task with id {task_id!r}")
        self._doc = {**self._doc, "tasks": new_tasks}
        self._save()
        return deepcopy(found)


def _validate_date(value: str) -> None:
    """Fail fast on malformed dates at the store boundary."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"date must be YYYY-MM-DD, got {value!r}") from exc
