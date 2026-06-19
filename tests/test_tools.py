"""Tests for each tool and the registry/dispatcher guardrails."""

from __future__ import annotations

from datetime import date

from jarvis.config import Settings
from jarvis.tools import build_registry
from jarvis.tools.brief import build_daily_brief


def test_list_events_returns_seeded_events(registry):
    result = registry.dispatch("list_events", {})
    assert not result.is_error
    assert "Standup with the platform team" in result.content


def test_list_tasks_excludes_done_by_default(registry):
    result = registry.dispatch("list_tasks", {})
    assert "Draft Q3 roadmap outline" in result.content
    # The seeded done task should not appear by default.
    assert "Book travel for the Sam offsite" not in result.content


def test_list_tasks_include_done(registry):
    result = registry.dispatch("list_tasks", {"include_done": True})
    assert "Book travel for the Sam offsite" in result.content


def test_add_task_then_appears(registry):
    add = registry.dispatch("add_task", {"title": "Write the launch post"})
    assert not add.is_error
    listed = registry.dispatch("list_tasks", {})
    assert "Write the launch post" in listed.content


def test_add_task_empty_title_is_error(registry):
    result = registry.dispatch("add_task", {"title": "  "})
    assert result.is_error


def test_complete_task_marks_done(store, settings):
    registry = build_registry(store, settings)
    add = store.add_task("Temp task")
    result = registry.dispatch("complete_task", {"task_id": add["id"]})
    assert not result.is_error
    assert add["id"] in result.content
    # No longer in the open list.
    assert "Temp task" not in registry.dispatch("list_tasks", {}).content


def test_complete_unknown_task_is_error(registry):
    result = registry.dispatch("complete_task", {"task_id": "task-does-not-exist"})
    assert result.is_error


def test_add_event_and_filter_by_date(registry):
    today = date.today().isoformat()
    registry.dispatch("add_event", {"title": "Demo call", "date": today, "time": "11:00"})
    result = registry.dispatch("list_events", {"date": today})
    assert "Demo call" in result.content


def test_add_event_bad_date_is_error(registry):
    result = registry.dispatch("add_event", {"title": "X", "date": "not-a-date"})
    assert result.is_error


def test_add_reminder(registry):
    result = registry.dispatch("add_reminder", {"title": "Pay invoice"})
    assert not result.is_error
    assert "Pay invoice" in result.content


def test_web_search_mock_is_labeled(registry):
    result = registry.dispatch("web_search", {"query": "agent loops"})
    assert not result.is_error
    assert "SYNTHETIC SEARCH" in result.content


def test_web_search_empty_query_is_error(registry):
    result = registry.dispatch("web_search", {"query": ""})
    assert result.is_error


def test_web_search_real_path_stub(store):
    settings = Settings(
        api_key=None, model_provider="anthropic", model_id="claude-opus-4-8",
        allow_real_web_search=True,
    )
    registry = build_registry(store, settings)
    result = registry.dispatch("web_search", {"query": "x"})
    assert "REAL WEB SEARCH ENABLED" in result.content


def test_daily_brief_tool_and_function_agree(registry, store):
    via_tool = registry.dispatch("daily_brief", {}).content
    via_fn = build_daily_brief(store)
    assert via_tool == via_fn
    assert "Daily brief for" in via_tool


# --- registry / dispatcher guardrails -----------------------------------------


def test_dispatch_unknown_tool_is_error(registry):
    result = registry.dispatch("not_a_tool", {})
    assert result.is_error


def test_anthropic_tools_only_allowed(registry):
    schemas = registry.anthropic_tools()
    names = {s["name"] for s in schemas}
    # Every advertised tool is on the allow-list.
    assert names == set(registry.names())
    for schema in schemas:
        assert "input_schema" in schema and "description" in schema


def test_is_write_flags(registry):
    assert registry.is_write("add_task")
    assert registry.is_write("complete_task")
    assert not registry.is_write("list_tasks")
    assert not registry.is_write("daily_brief")


def test_mcp_schema_shape(registry):
    tool = registry.get("add_task")
    mcp = tool.to_mcp_schema()
    assert mcp["name"] == "add_task"
    assert "inputSchema" in mcp  # MCP uses camelCase
