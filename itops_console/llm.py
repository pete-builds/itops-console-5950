"""The model client: one chat completion through the OpenAI-compatible gateway (C12).

This is the only module that imports ``openai`` (architecture rule B2).
Library errors become ``LlmUnavailable`` with a fixed short reason, never the
raw exception text, which can echo request details (NFR design Q3, MS-6).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

import openai
from pydantic import SecretStr

MAX_COMPLETION_TOKENS: Final = 2000
MAX_RETRIES: Final = 1


class LlmUnavailable(Exception):
    """The model could not answer; ``reason`` is short and safe to show."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ToolCall:
    """One tool call requested by the model."""

    call_id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class TokenUsage:
    """Tokens reported for one call (or estimated, NFR design Q1)."""

    prompt_tokens: int
    completion_tokens: int

    @property
    def total(self) -> int:
        """Prompt plus completion tokens."""
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class ModelTurn:
    """One model reply: text, any tool calls, token use and why it stopped."""

    text: str
    tool_calls: tuple[ToolCall, ...]
    usage: TokenUsage
    finish_reason: str


def estimate_usage(messages: Sequence[dict[str, Any]], reply_text: str) -> TokenUsage:
    """Characters divided by 4, used when the gateway reports no usage (fail-safe)."""
    sent = sum(
        len(str(m.get("content") or "")) + len(str(m.get("tool_calls") or "")) for m in messages
    )
    return TokenUsage(max(1, sent // 4), max(1, len(reply_text) // 4))


def _reason(exc: Exception) -> str:
    if isinstance(exc, openai.AuthenticationError):
        return "authentication failed (check LLM_API_KEY)"
    if isinstance(exc, openai.APITimeoutError):
        return "timed out"
    if isinstance(exc, openai.APIConnectionError):
        return "cannot connect to the gateway"
    if isinstance(exc, openai.RateLimitError):
        return "rate limited by the gateway"
    if isinstance(exc, openai.APIStatusError):
        return f"gateway error {exc.status_code}"
    return f"unexpected model error ({type(exc).__name__})"


def _as_text(value: Any) -> str:
    """Arguments or content as text; objects are serialized (A4)."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, default=str)


def _parse(response: Any, messages: Sequence[dict[str, Any]]) -> ModelTurn:
    """Turn a chat completion into a ModelTurn; raise on anything unreadable."""
    choices = response.choices
    if not choices:
        raise LlmUnavailable("the gateway returned no answer")
    choice = choices[0]
    message = choice.message
    if message is None:
        raise LlmUnavailable("unreadable gateway reply")
    text = _as_text(message.content)
    calls = tuple(
        ToolCall(str(c.id), str(c.function.name), _as_text(c.function.arguments) or "{}")
        for c in (message.tool_calls or [])
        if getattr(c, "function", None) is not None
    )
    usage_obj = getattr(response, "usage", None)
    prompt = getattr(usage_obj, "prompt_tokens", None)
    completion = getattr(usage_obj, "completion_tokens", None)
    if isinstance(prompt, int) and isinstance(completion, int) and prompt + completion > 0:
        usage = TokenUsage(prompt, completion)
    else:
        usage = estimate_usage(messages, text + "".join(c.arguments_json for c in calls))
    return ModelTurn(text, calls, usage, str(choice.finish_reason or ""))


class LlmClient:
    """Chat completions with tools through the gateway configured in settings."""

    def __init__(
        self,
        base_url: str,
        api_key: SecretStr,
        model: str,
        timeout_secs: float,
    ) -> None:
        self._model = model
        self._client = openai.AsyncOpenAI(
            api_key=api_key.get_secret_value(),
            base_url=base_url,
            timeout=timeout_secs,
            max_retries=MAX_RETRIES,
        )

    @property
    def model(self) -> str:
        """The configured model name."""
        return self._model

    async def complete(
        self,
        messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] = (),
        max_tokens: int = MAX_COMPLETION_TOKENS,
    ) -> ModelTurn:
        """One chat completion; raise LlmUnavailable on any failure."""
        try:
            kwargs: dict[str, Any] = {
                "model": self._model,
                "messages": list(messages),
                "max_tokens": min(max_tokens, MAX_COMPLETION_TOKENS),
            }
            if tools:
                kwargs["tools"] = list(tools)
            response = await self._client.chat.completions.create(**kwargs)
        except openai.OpenAIError as exc:
            raise LlmUnavailable(_reason(exc)) from None
        try:
            return _parse(response, messages)
        except LlmUnavailable:
            raise
        except Exception:  # an HTML page, a null message, a missing field (A8)
            raise LlmUnavailable("unreadable gateway reply") from None

    async def close(self) -> None:
        """Close the HTTP connection pool."""
        await self._client.close()
