"""Tests for the agent loop: planning, tool dispatch, and guardrails (mock mode)."""

from __future__ import annotations

from jarvis.agent import Agent


def test_brief_request_plans_and_calls_daily_brief(registry, settings):
    agent = Agent(registry, settings)
    result = agent.run("give me my daily brief")
    assert result.mock is True
    assert "[MOCK MODE" in result.answer
    tool_steps = [s for s in result.steps if s.kind == "tool"]
    assert any(s.tool == "daily_brief" for s in tool_steps)


def test_task_request_lists_tasks(registry, settings):
    agent = Agent(registry, settings)
    result = agent.run("what tasks do I have?")
    assert any(s.tool == "list_tasks" for s in result.steps if s.kind == "tool")
    assert "Draft Q3 roadmap outline" in result.answer


def test_calendar_request_lists_events(registry, settings):
    agent = Agent(registry, settings)
    result = agent.run("what's on my calendar?")
    assert any(s.tool == "list_events" for s in result.steps if s.kind == "tool")


def test_search_request_uses_web_search(registry, settings):
    agent = Agent(registry, settings)
    result = agent.run("search for MCP tool patterns")
    assert any(s.tool == "web_search" for s in result.steps if s.kind == "tool")
    assert "SYNTHETIC SEARCH" in result.answer


def test_trajectory_starts_with_plan_and_ends_with_answer(registry, settings):
    agent = Agent(registry, settings)
    result = agent.run("brief me")
    assert result.steps[0].kind == "plan"
    assert result.steps[-1].kind == "answer"


def test_write_confirmation_denied_is_fed_back(store, settings):
    """A denied write tool should produce a 'denied' step, not crash."""
    from jarvis.tools import build_registry

    registry = build_registry(store, settings)
    agent = Agent(registry, settings, confirm=lambda name, args: False)
    # Drive a write tool directly through the shared executor used by the loop.
    steps: list = []
    obs = agent._execute("add_task", {"title": "blocked"}, steps)
    assert "declined" in obs.lower()
    assert steps and steps[0].kind == "denied"
    # The task was never written.
    assert "blocked" not in registry.dispatch("list_tasks", {}).content


def test_write_confirmation_allowed_executes(store, settings):
    from jarvis.tools import build_registry

    registry = build_registry(store, settings)
    agent = Agent(registry, settings, confirm=lambda name, args: True)
    steps: list = []
    obs = agent._execute("add_task", {"title": "allowed"}, steps)
    assert "Captured" in obs
    assert "allowed" in registry.dispatch("list_tasks", {}).content


def test_max_steps_guardrail_bounds_mock_calls(registry, settings):
    """The loop must never exceed the configured step ceiling."""
    agent = Agent(registry, settings, max_steps=1)
    result = agent.run("brief me")
    tool_steps = [s for s in result.steps if s.kind == "tool"]
    assert len(tool_steps) <= 1
