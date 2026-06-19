"""The agent loop: plan -> call tools -> observe -> repeat -> answer.

Guardrails baked in:
  * max steps        — the loop stops after MAX_AGENT_STEPS iterations.
  * tool allow-list  — the registry refuses tools outside ALLOWED_TOOLS.
  * write confirmation — before any "write" tool runs, a confirm callback is
                         consulted; a denial is fed back as an observation.

Two backends share one loop:
  * Real path  — the Anthropic Messages API drives tool use (when a key is set).
  * Mock path  — a deterministic keyword planner picks tools so tests and the
                 default offline demo run with zero secrets and zero network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .config import MAX_AGENT_STEPS, Settings
from .tools import Registry

# A confirm callback returns True to allow a write tool, False to deny.
ConfirmFn = Callable[[str, dict[str, Any]], bool]


def _always_allow(_name: str, _args: dict[str, Any]) -> bool:
    return True


@dataclass
class Step:
    """One observable step in an agent trajectory (for transparency/tests)."""

    kind: str  # "plan" | "tool" | "denied" | "answer"
    detail: str
    tool: str | None = None
    tool_input: dict[str, Any] | None = None


@dataclass
class AgentResult:
    """The final answer plus the full trajectory and the backend used."""

    answer: str
    steps: list[Step] = field(default_factory=list)
    mock: bool = False


SYSTEM_PROMPT = (
    "You are personal-jarvis, a concise CLI personal assistant. You have tools "
    "for the user's local calendar, reminders, tasks, a daily brief, and web "
    "search. Use a tool when it would improve the answer; otherwise answer "
    "directly. When you have what you need, give a short, plain-text answer."
)


class Agent:
    """Runs the plan/act/observe loop over a tool registry."""

    def __init__(
        self,
        registry: Registry,
        settings: Settings,
        confirm: ConfirmFn | None = None,
        max_steps: int = MAX_AGENT_STEPS,
    ) -> None:
        self._registry = registry
        self._settings = settings
        self._confirm = confirm or _always_allow
        self._max_steps = max_steps

    def run(self, user_message: str) -> AgentResult:
        if self._settings.mock_mode:
            return self._run_mock(user_message)
        return self._run_real(user_message)

    # --- shared tool execution (used by both backends) ----------------------

    def _execute(self, name: str, args: dict[str, Any], steps: list[Step]) -> str:
        """Run one tool with the write-confirmation guardrail. Returns observation."""
        if self._registry.is_write(name) and not self._confirm(name, args):
            steps.append(
                Step(kind="denied", detail=f"write to {name} denied", tool=name,
                     tool_input=args)
            )
            return f"User declined the write action {name!r}. Do not retry it."
        result = self._registry.dispatch(name, args)
        steps.append(
            Step(kind="tool", detail=result.content, tool=name, tool_input=args)
        )
        return result.content

    # --- deterministic mock backend ----------------------------------------

    def _run_mock(self, user_message: str) -> AgentResult:
        """A small keyword planner — no LLM, fully deterministic.

        It is intentionally simple: it demonstrates the *shape* of an agent loop
        (plan -> act -> observe -> answer) without needing a model. The real
        path below is what runs when ANTHROPIC_API_KEY is present.
        """
        steps: list[Step] = []
        text = user_message.lower()
        plan = self._mock_plan(text)
        steps.append(Step(kind="plan", detail=f"mock plan: {plan['why']}"))

        observations: list[str] = []
        for call in plan["calls"][: self._max_steps]:
            obs = self._execute(call["name"], call.get("input", {}), steps)
            observations.append(obs)

        answer = self._mock_answer(plan, observations)
        steps.append(Step(kind="answer", detail=answer))
        return AgentResult(answer=answer, steps=steps, mock=True)

    @staticmethod
    def _mock_plan(text: str) -> dict[str, Any]:
        """Map keywords to a tool plan. Deterministic and dependency-free."""
        if "brief" in text or "my day" in text or "summary" in text:
            return {"why": "user asked for a daily brief", "intent": "brief",
                    "calls": [{"name": "daily_brief", "input": {}}]}
        if "task" in text or "to-do" in text or "todo" in text:
            return {"why": "user asked about tasks", "intent": "tasks",
                    "calls": [{"name": "list_tasks", "input": {}}]}
        if any(k in text for k in ("calendar", "schedule", "event", "meeting")):
            return {"why": "user asked about the calendar", "intent": "events",
                    "calls": [{"name": "list_events", "input": {}}]}
        if "search" in text or "look up" in text or "find" in text:
            return {"why": "user asked to search the web", "intent": "search",
                    "calls": [{"name": "web_search", "input": {"query": text}}]}
        # Default: give a brief — the most useful no-keyword answer.
        return {"why": "no specific intent; defaulting to a daily brief",
                "intent": "brief", "calls": [{"name": "daily_brief", "input": {}}]}

    @staticmethod
    def _mock_answer(plan: dict[str, Any], observations: list[str]) -> str:
        body = "\n".join(observations) if observations else "(no tool output)"
        return f"[MOCK MODE — set ANTHROPIC_API_KEY for real LLM]\n{body}"

    # --- real Anthropic backend --------------------------------------------

    def _run_real(self, user_message: str) -> AgentResult:
        import anthropic  # imported lazily so mock mode needs no dependency

        client = anthropic.Anthropic(api_key=self._settings.api_key)
        tools = self._registry.anthropic_tools()
        messages: list[dict[str, Any]] = [
            {"role": "user", "content": user_message}
        ]
        steps: list[Step] = []

        for _ in range(self._max_steps):
            response = client.messages.create(
                model=self._settings.model_id,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                tools=tools,
                messages=messages,
            )

            # Record any assistant text as a plan/answer trace.
            for block in response.content:
                if block.type == "text" and block.text.strip():
                    steps.append(Step(kind="plan", detail=block.text.strip()))

            if response.stop_reason != "tool_use":
                answer = _first_text(response.content) or "(no text response)"
                steps.append(Step(kind="answer", detail=answer))
                return AgentResult(answer=answer, steps=steps, mock=False)

            # Echo the assistant turn (preserving tool_use blocks) then answer
            # each tool_use with a tool_result.
            messages.append({"role": "assistant", "content": response.content})
            tool_results: list[dict[str, Any]] = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                obs = self._execute(block.name, dict(block.input or {}), steps)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": obs,
                    }
                )
            messages.append({"role": "user", "content": tool_results})

        # Hit the step ceiling — stop gracefully (guardrail).
        answer = "Reached the step limit before finishing. Partial work above."
        steps.append(Step(kind="answer", detail=answer))
        return AgentResult(answer=answer, steps=steps, mock=False)


def _first_text(content: list[Any]) -> str | None:
    for block in content:
        if getattr(block, "type", None) == "text":
            return block.text
    return None
