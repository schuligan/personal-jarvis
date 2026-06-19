# personal-jarvis

A CLI personal AI assistant with an **explicit agent loop** and an **MCP-style tool layer**. It plans, calls local tools, observes the results, repeats, and answers — with real guardrails (a step ceiling, a tool allow-list, and confirmation before any write).

It runs **fully offline with no API key**: when `ANTHROPIC_API_KEY` is absent it degrades to a clearly-labeled deterministic mock so the demo and the test suite run in CI with zero secrets. Set a key to switch on the real Claude (`claude-opus-4-8`) path.

## The problem

"Personal assistant" demos usually hide the interesting part: the loop. They either make one LLM call and stop, or bury tool execution behind a framework you can't inspect. This repo shows the loop in the open — a small, readable `plan → act → observe → answer` cycle over a tool registry shaped exactly like a Model Context Protocol (MCP) server, with the safety rails an agent actually needs.

## Architecture: the agent loop + tool layer

```mermaid
flowchart TD
    U([User: jarvis ask &quot;...&quot;]) --> A[Agent loop]

    subgraph LOOP[Agent loop &mdash; max steps guardrail]
        A --> P[Plan: pick a tool or answer]
        P -->|answer| DONE([Final answer])
        P -->|tool call| G{Write tool?}
        G -->|yes| C{Confirm?}
        C -->|denied| OBS[Observe: feed denial back]
        C -->|allowed| D[Dispatch via registry]
        G -->|no| D
        D --> OBS
        OBS --> P
    end

    subgraph REG[MCP-style tool registry &mdash; allow-list]
        T1[list_events / add_event / add_reminder]
        T2[list_tasks / add_task / complete_task]
        T3[daily_brief]
        T4[web_search &mdash; synthetic in mock]
    end

    D --> REG
    REG --> S[(Local JSON store&#10;synthetic data)]

    A -.->|key set| LLM[Claude claude-opus-4-8]
    A -.->|no key| MOCK[Deterministic mock planner]
```

- **Agent** (`jarvis/agent.py`) — one loop, two backends. The real backend drives tool use through the Anthropic Messages API with adaptive thinking; the mock backend uses a deterministic keyword planner so everything runs offline.
- **Tool registry** (`jarvis/tools/`) — every tool is a `Tool` with a `name`, `description`, and JSON Schema (`input_schema`). The `Registry` renders them for the Messages API and dispatches calls against an allow-list. This is the same `{name, description, inputSchema}` contract an MCP server advertises — see [MCP mapping](#mcp-mapping).
- **Store** (`jarvis/store.py`) — a single local JSON file with synthetic events and tasks. Immutable update patterns; writes persist atomically.

## Quickstart

```bash
# 1. Clone and enter
cd personal-jarvis

# 2. (recommended) virtualenv
python3 -m venv .venv && source .venv/bin/activate

# 3. Install. Mock mode needs only pydantic + rich:
pip install -e .
#    For the real Claude path, add the anthropic SDK:
pip install -e ".[llm]"
#    For tests:
pip install -e ".[dev]"

# 4. Run it (no key needed — mock mode)
jarvis brief
jarvis ask "what's on my plate today?" --trace
```

To use the real LLM path, copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`, and export it (the CLI reads from the environment):

```bash
cp .env.example .env   # then edit
export ANTHROPIC_API_KEY=sk-ant-...
jarvis ask "summarize my day and suggest what to do first"
```

## Example interactions

Output shapes below; exact text varies with your store contents.

**1. Daily brief**
```text
$ jarvis brief
╭───────────────── daily brief ─────────────────╮
│ Daily brief for 2026-06-19                     │
│ ================================               │
│ Schedule (2 event(s)):                         │
│   09:30  Standup with the platform team        │
│   14:00  1:1 with Alex                          │
│ Reminders (1):                                 │
│   - Submit Acme Co integration proposal         │
│ Open tasks (2):                                │
│   - Draft Q3 roadmap outline                    │
│   - Review Jordan's pull request                │
╰────────────────────────────────────────────────╯
```

**2. Ask the agent (mock mode), with the trajectory**
```text
$ jarvis ask "what tasks do I have?" --trace
[MOCK MODE — set ANTHROPIC_API_KEY for real LLM]
· plan: mock plan: user asked about tasks
· tool: list_tasks
· answer: answer
╭──────────────── jarvis ────────────────╮
│ [MOCK MODE — set ANTHROPIC_API_KEY ...] │
│ - [ ] Draft Q3 roadmap outline (task-...)│
│ - [ ] Review Jordan's pull request (...)│
╰─────────────────────────────────────────╯
```

**3. Capture a task**
```text
$ jarvis task add "Write the launch post"
Captured 'Write the launch post' (task-1a2b3c4d).
```

**4. Set a reminder**
```text
$ jarvis remind "Renew the TLS cert" --date 2026-07-01
Reminder set 'Renew the TLS cert' for 2026-07-01 (evt-9f8e7d6c).
```

**5. Web search (synthetic in mock mode, clearly labeled)**
```text
$ jarvis ask "search for MCP tool patterns"
[MOCK MODE — set ANTHROPIC_API_KEY for real LLM]
[SYNTHETIC SEARCH — offline mock] top results for 'search for mcp tool patterns':
1. example.com — Model Context Protocol overview ...
```

## MCP mapping

The tool layer mirrors MCP one-to-one:

| MCP concept | This repo |
|---|---|
| `tools/list` entry `{name, description, inputSchema}` | `Tool.to_mcp_schema()` |
| `tools/call` `{name, arguments}` | `Registry.dispatch(name, arguments)` |
| Server hosting the tools | `Registry` |

To expose these as a real MCP server you would wrap the same `Tool` objects in an MCP server's `tools/list` and `tools/call` handlers — no tool logic changes. The objects already speak the right shape.

## Stack

- **Python 3.11+**
- **anthropic** (optional) — real LLM path, `claude-opus-4-8` with adaptive thinking
- **pydantic**, **rich** — settings and CLI output
- **pytest** — fully offline test suite (agent loop, every tool, the daily brief)

## Roadmap

- [x] Explicit `plan → act → observe → answer` loop with max-step guardrail
- [x] MCP-style tool registry (base interface, JSON schema, dispatcher, allow-list)
- [x] Calendar / reminders / tasks / daily brief / web-search tools on local JSON
- [x] Write-confirmation guardrail before any mutating action
- [x] Deterministic offline mock mode + real Claude path
- [ ] Stand up an actual MCP server wrapping the registry
- [ ] Streaming responses in the real path
- [ ] Voice front-end (out of scope for now; speech-to-text → `ask`, text-to-speech on the answer)
- [ ] Pluggable real web-search provider behind `JARVIS_ENABLE_WEB_SEARCH`

## About

Personal project, built with Claude Code (AI-assisted). It demonstrates agent-loop and tool-use **patterns**, not production scale. All sample data is **synthetic** (fictional people Alex/Jordan/Sam, Acme Co, example.com). No real API keys or secrets are bundled; the real LLM path reads its key from the environment only.

## Origin

This is a **clean-room, generic version** of tooling I build and use locally for real operational and process work. The internal originals stay private; this public version is sanitized — synthetic data only, no proprietary logic — and generalized so anyone (including me) can reuse it via [Claude Code](https://claude.com/claude-code). Built and maintained AI-assisted.
