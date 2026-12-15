"""The hand-written, bounded tool loop (C14; A5 to A9, FR-AGT-5, FR-AGT-6).

The model reads through the registry and answers in words. Every model turn,
tool call and tool result is emitted as an event. The loop stops when the
model answers without tool calls, at the step or token limit, or when the
model is unavailable, and always says why.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final, Protocol

from itops_console.agent.prompts import tool_result_message
from itops_console.agent.tools import ToolRegistry
from itops_console.events import EventBus, EventKind, Severity
from itops_console.llm import LlmUnavailable, ModelTurn

MAX_TOOL_CALLS_PER_TURN: Final = 8


class Model(Protocol):
    """Anything that completes a chat with tools (the LLM client or a scripted fake)."""

    async def complete(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] = (),
        max_tokens: int = ...,
    ) -> ModelTurn: ...


@dataclass(frozen=True)
class AgentLimits:
    """Per-question limits from settings."""

    max_steps: int
    max_tokens: int
    max_tool_calls_per_turn: int = MAX_TOOL_CALLS_PER_TURN


class StopReason(StrEnum):
    """Why the loop stopped."""

    ANSWERED = "answered"
    STEP_LIMIT = "step_limit"
    TOKEN_LIMIT = "token_limit"  # noqa: S105 (a stop reason, not a password)
    LLM_UNAVAILABLE = "llm_unavailable"


@dataclass(frozen=True)
class AgentOutcome:
    """The result of one question."""

    text: str
    stop_reason: StopReason
    steps: int
    tokens_used: int
    messages: tuple[dict[str, Any], ...]


def _assistant_message(turn: ModelTurn) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": turn.text or None}
    if turn.tool_calls:
        message["tool_calls"] = [
            {
                "id": c.call_id,
                "type": "function",
                "function": {"name": c.name, "arguments": c.arguments_json},
            }
            for c in turn.tool_calls
        ]
    return message


class AgentLoop:
    """Runs model turns and read-tool calls within the limits."""

    def __init__(
        self, model: Model, tools: ToolRegistry, events: EventBus, limits: AgentLimits
    ) -> None:
        self._model = model
        self._tools = tools
        self._events = events
        self._limits = limits

    async def run(
        self, messages: Sequence[dict[str, Any]], session_id: str, device_id: str
    ) -> AgentOutcome:
        """Run until answered or a limit is reached, emitting each step."""
        history = list(messages)
        tokens = 0
        steps = 0
        text = ""
        reason = StopReason.STEP_LIMIT
        tool_specs = self._tools.openai_tools()
        while steps < self._limits.max_steps:
            steps += 1
            try:
                turn = await self._model.complete(history, tool_specs)
            except LlmUnavailable as exc:
                self._events.emit(
                    EventKind.LLM_UNAVAILABLE, session_id, Severity.WARNING, reason=exc.reason
                )
                reason = StopReason.LLM_UNAVAILABLE
                text = f"model unavailable: {exc.reason}"
                break
            tokens += turn.usage.total
            history.append(_assistant_message(turn))
            self._events.emit(
                EventKind.MODEL_TURN,
                session_id,
                step=steps,
                text=turn.text,
                tool_calls=[c.name for c in turn.tool_calls],
                tokens=turn.usage.total,
            )
            text = turn.text
            if not turn.tool_calls:
                reason = StopReason.ANSWERED
                break
            for index, call in enumerate(turn.tool_calls):
                self._events.emit(
                    EventKind.TOOL_CALL,
                    session_id,
                    call_id=call.call_id,
                    tool=call.name,
                    arguments=call.arguments_json[:2000],
                )
                if index >= self._limits.max_tool_calls_per_turn:
                    outcome_content: dict[str, Any] | str = {
                        "error": "too many tool calls in one turn"
                    }
                    ok = False
                    audit_ref: str | None = None
                    error: str | None = "too many tool calls in one turn"
                else:
                    outcome = await self._tools.call(
                        call.call_id, call.name, call.arguments_json, device_id
                    )
                    outcome_content, ok = outcome.content, outcome.ok
                    audit_ref, error = outcome.audit_ref, outcome.error
                self._events.emit(
                    EventKind.TOOL_RESULT,
                    session_id,
                    Severity.INFO if ok else Severity.WARNING,
                    call_id=call.call_id,
                    tool=call.name,
                    ok=ok,
                    audit_ref=audit_ref,
                    error=error,
                    content=outcome_content,
                )
                history.append(
                    tool_result_message(call.call_id, call.name, outcome_content, audit_ref, ok)
                )
            if tokens >= self._limits.max_tokens:
                reason = StopReason.TOKEN_LIMIT
                break
        if reason is StopReason.STEP_LIMIT:
            text = text or ""
        self._events.emit(
            EventKind.AGENT_STOPPED,
            session_id,
            Severity.INFO if reason is StopReason.ANSWERED else Severity.WARNING,
            reason=reason.value,
            steps=steps,
            tokens=tokens,
        )
        return AgentOutcome(text, reason, steps, tokens, tuple(history))
