"""A scripted fake model: returns preset turns and records what it was sent."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from itops_console.llm import LlmUnavailable, ModelTurn, TokenUsage, ToolCall


def call(name: str, call_id: str = "c1", **arguments: Any) -> ToolCall:
    return ToolCall(call_id, name, json.dumps(arguments))


def turn(text: str = "", *calls: ToolCall, tokens: int = 100) -> ModelTurn:
    return ModelTurn(text, tuple(calls), TokenUsage(tokens - 10, 10), "stop")


class ScriptedModel:
    """Plays back turns in order; an exception in the script is raised instead."""

    def __init__(self, script: Sequence[ModelTurn | LlmUnavailable]) -> None:
        self._script = list(script)
        self.requests: list[list[dict[str, Any]]] = []
        self.tools_offered: list[list[str]] = []
        self.overrun = False  # set when called past the script (T9 would otherwise hide it)

    async def complete(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] = (),
        max_tokens: int = 2000,
    ) -> ModelTurn:
        self.requests.append([dict(m) for m in messages])
        self.tools_offered.append([t["function"]["name"] for t in tools])
        if not self._script:
            self.overrun = True
            raise AssertionError("the model was called more times than the test scripted")
        step = self._script.pop(0)
        if isinstance(step, LlmUnavailable):
            raise step
        return step
