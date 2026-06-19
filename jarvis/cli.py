"""`jarvis` CLI — subcommands ask / brief / task / remind.

Design notes:
  * `ask` routes through the full agent loop (mock or real).
  * `brief`, `task`, `remind` call tools directly — they represent deliberate
    user actions, so their writes auto-confirm (no double prompt). The agent
    loop's `ask` path is where confirmation prompts apply to write tools.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

from rich.console import Console
from rich.panel import Panel

from .agent import Agent
from .config import load_settings
from .store import Store
from .tools import build_registry
from .tools.brief import build_daily_brief

console = Console()


def _make_confirm(assume_yes: bool):
    """Return a confirm callback for write tools during `ask`."""

    def confirm(name: str, args: dict[str, Any]) -> bool:
        if assume_yes:
            return True
        if not sys.stdin.isatty():
            # Non-interactive and not --yes: refuse writes (safe default).
            console.print(
                f"[yellow]Refusing write {name!r} (non-interactive; pass "
                f"--yes to allow).[/yellow]"
            )
            return False
        prompt = f"[bold]Allow write[/bold] {name}({args})? [y/N] "
        console.print(prompt, end="")
        answer = input().strip().lower()
        return answer in {"y", "yes"}

    return confirm


def cmd_ask(args: argparse.Namespace) -> int:
    settings = load_settings()
    store = Store()
    registry = build_registry(store, settings)
    agent = Agent(registry, settings, confirm=_make_confirm(args.yes))

    if settings.mock_mode:
        console.print(
            "[dim][MOCK MODE — set ANTHROPIC_API_KEY for real LLM][/dim]"
        )

    result = agent.run(args.message)

    if args.trace:
        for step in result.steps:
            label = step.tool or step.kind
            console.print(f"[dim]· {step.kind}:[/dim] [cyan]{label}[/cyan]")
    console.print(Panel(result.answer, title="jarvis", border_style="green"))
    return 0


def cmd_brief(_args: argparse.Namespace) -> int:
    store = Store()
    console.print(Panel(build_daily_brief(store), title="daily brief",
                        border_style="blue"))
    return 0


def cmd_task(args: argparse.Namespace) -> int:
    store = Store()
    if args.task_cmd == "add":
        task = store.add_task(title=args.title)
        console.print(f"[green]Captured[/green] {task['title']!r} ({task['id']}).")
    elif args.task_cmd == "list":
        tasks = store.list_tasks(include_done=args.all)
        if not tasks:
            console.print("No open tasks. Inbox zero.")
        for t in tasks:
            mark = "x" if t.get("done") else " "
            console.print(f"[{mark}] {t['title']} [dim]({t['id']})[/dim]")
    elif args.task_cmd == "complete":
        task = store.complete_task(task_id=args.task_id)
        console.print(f"[green]Completed[/green] {task['title']!r} ({task['id']}).")
    return 0


def cmd_remind(args: argparse.Namespace) -> int:
    store = Store()
    from datetime import date

    on_date = args.date or date.today().isoformat()
    event = store.add_event(
        title=args.title, on_date=on_date, time=args.time or "", kind="reminder"
    )
    console.print(
        f"[green]Reminder set[/green] {event['title']!r} for {event['date']} "
        f"({event['id']})."
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jarvis",
        description="A CLI personal AI assistant with an explicit agent loop.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ask = sub.add_parser("ask", help="Ask the agent (runs the tool-use loop).")
    p_ask.add_argument("message", help="Your natural-language request.")
    p_ask.add_argument("--trace", action="store_true",
                       help="Print the agent's step trajectory.")
    p_ask.add_argument("--yes", action="store_true",
                       help="Auto-confirm write actions.")
    p_ask.set_defaults(func=cmd_ask)

    p_brief = sub.add_parser("brief", help="Print today's daily brief.")
    p_brief.set_defaults(func=cmd_brief)

    p_task = sub.add_parser("task", help="Manage tasks.")
    task_sub = p_task.add_subparsers(dest="task_cmd", required=True)
    t_add = task_sub.add_parser("add", help="Add a task.")
    t_add.add_argument("title")
    t_list = task_sub.add_parser("list", help="List tasks.")
    t_list.add_argument("--all", action="store_true", help="Include done tasks.")
    t_done = task_sub.add_parser("complete", help="Complete a task by id.")
    t_done.add_argument("task_id")
    p_task.set_defaults(func=cmd_task)

    p_remind = sub.add_parser("remind", help="Add a reminder.")
    p_remind.add_argument("title")
    p_remind.add_argument("--date", help="ISO date YYYY-MM-DD (default today).")
    p_remind.add_argument("--time", help="24h HH:MM, optional.")
    p_remind.set_defaults(func=cmd_remind)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, KeyError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
