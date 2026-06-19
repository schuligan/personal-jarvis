# Implementation Plan — personal-jarvis

## Goals

1. Demonstrate an **explicit agent loop** (`plan → act → observe → repeat → answer`) that a reader can follow top-to-bottom in one file.
2. Show a **tool-use layer shaped like MCP** — a base `Tool` interface, JSON schema per tool, a registry, and a dispatcher — so the jump to a real MCP server is obvious.
3. Be **safe and runnable by a stranger**: no secrets, synthetic data, fully offline by default, with a real Claude path that activates only when a key is present.
4. Bake in **guardrails** that a real agent needs: a step ceiling, a tool allow-list, and confirmation before any write.

## Architecture

```
jarvis/
├── config.py        # env-resolved Settings, guardrail constants, allow-lists
├── store.py         # local JSON store (synthetic events + tasks), immutable writes
├── agent.py         # the loop: mock backend + real Anthropic backend
├── cli.py           # `jarvis` entrypoint: ask / brief / task / remind
└── tools/
    ├── base.py      # Tool ABC, ToolResult, Registry/dispatcher
    ├── calendar.py  # list_events, add_event, add_reminder
    ├── tasks.py     # list_tasks, add_task, complete_task
    ├── brief.py     # daily_brief (tool + pure build_daily_brief fn)
    ├── web_search.py# synthetic-in-mock, real-path stub behind an env flag
    └── __init__.py  # build_registry() factory
tests/               # pytest: tools, agent loop, CLI — all offline
```

Layering: `cli` → `agent` → `tools/Registry` → individual `Tool`s → `store`. Config is read once at the edge and passed down (no global mutable state).

## Agent-loop design

One loop, two backends, sharing a single `_execute()` that enforces the write-confirmation guardrail.

- **Real backend** (`_run_real`): the Anthropic Messages API with `tools=registry.anthropic_tools()` and `thinking={"type": "adaptive"}` (the recommended mode for `claude-opus-4-8`). On `stop_reason == "tool_use"` it echoes the assistant turn (preserving `tool_use` blocks), runs each tool, and replies with `tool_result` blocks — the canonical manual agentic loop. It stops on `end_turn`/any non-tool stop, or when the step ceiling is hit.
- **Mock backend** (`_run_mock`): a deterministic keyword planner maps the request to a tool plan, executes it through the same `_execute()`, and returns a clearly-labeled answer. This makes the loop's *shape* observable and testable without a model or network.

Every run returns an `AgentResult` carrying the final answer **and** the full `Step` trajectory (`plan` / `tool` / `denied` / `answer`), which `--trace` renders and tests assert on.

## Tool / guardrail design

- **Tool contract**: `name`, `description`, `input_schema` (JSON Schema), `is_write`, and `run(arguments) -> ToolResult`. `to_anthropic_schema()` and `to_mcp_schema()` render the two wire shapes from the same object.
- **Registry**: registration with duplicate detection; `anthropic_tools()` only emits allow-listed tools; `dispatch()` refuses anything off the allow-list and contains `ValueError`/`KeyError` as user-facing `ToolResult(is_error=True)` rather than crashing the loop.
- **Guardrails**:
  - *Max steps* — `MAX_AGENT_STEPS` bounds both backends.
  - *Allow-list* — `ALLOWED_TOOLS` gates both schema emission and dispatch.
  - *Write confirmation* — `WRITE_TOOLS` are flagged `is_write`; the loop consults a `confirm` callback before running them. In the CLI, `ask` prompts interactively (or refuses non-interactively unless `--yes`); the direct subcommands (`task add`, `remind`) auto-confirm because they *are* the user's deliberate action.

## Decisions & trade-offs

- **Mock mode as the default, not an afterthought.** The prompt requires offline CI with no secrets. Making mock the default (rather than erroring on a missing key) means the demo, tests, and a first-time clone all just work. Trade-off: the mock planner is keyword-based, not "intelligent" — but it faithfully exercises the loop and tools.
- **Direct-tool subcommands vs. routing everything through the agent.** `brief/task/remind` call tools directly for speed and determinism; only `ask` runs the full loop. This keeps the everyday commands snappy and the agent path focused on natural-language requests.
- **JSON file store over SQLite.** One inspectable file beats a binary DB for a teaching repo; `.gitignore` keeps it out of version control. Trade-off: no concurrency/transactions — fine at this scale.
- **Web search stub, not a live call.** Keeps the public repo dependency-free, offline-safe, and key-free. The real path is a clearly-marked integration point behind `JARVIS_ENABLE_WEB_SEARCH`.
- **`anthropic` is an optional dependency.** Mock mode imports nothing heavy; the SDK is imported lazily inside the real backend so the offline path has zero LLM dependencies.

## Phased plan

1. **Foundations** — config, immutable JSON store with synthetic seed data. ✅
2. **Tool layer** — base interface, registry/dispatcher, the five tool groups. ✅
3. **Agent loop** — shared executor, mock planner, real Anthropic backend, guardrails. ✅
4. **CLI** — `ask/brief/task/remind`, trace + confirmation. ✅
5. **Tests** — tools, agent loop (plan/dispatch/guardrail-stop), daily brief, CLI smoke. ✅
6. **Future** — real MCP server wrapper, streaming, pluggable search, voice front-end.
