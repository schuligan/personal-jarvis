"""Smoke tests for the CLI happy paths (mock mode, isolated store)."""

from __future__ import annotations

from jarvis.cli import main


def test_ask_runs_in_mock_mode(capsys):
    code = main(["ask", "give me my daily brief"])
    out = capsys.readouterr().out
    assert code == 0
    assert "MOCK MODE" in out


def test_brief_prints_summary(capsys):
    code = main(["brief"])
    out = capsys.readouterr().out
    assert code == 0
    assert "daily brief" in out.lower()


def test_task_add_and_list(capsys):
    assert main(["task", "add", "Ship the README"]) == 0
    assert "Captured" in capsys.readouterr().out
    assert main(["task", "list"]) == 0
    assert "Ship the README" in capsys.readouterr().out


def test_remind_sets_reminder(capsys):
    code = main(["remind", "Renew domain", "--date", "2026-07-01"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Reminder set" in out


def test_ask_with_trace_shows_steps(capsys):
    code = main(["ask", "what tasks do I have", "--trace"])
    out = capsys.readouterr().out
    assert code == 0
    assert "list_tasks" in out
