"""The LLM client without a network: response parsing and fixed error reasons (Q3, U3-NFR-8)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import openai
import pytest
from pydantic import SecretStr

from itops_console.llm import MAX_RETRIES, LlmClient, LlmUnavailable, estimate_usage

KEY = "-".join(["planted", "llm", "value"])  # not a real key


def client() -> LlmClient:
    return LlmClient("https://gw.example/v1", SecretStr(KEY), "claude-opus-5-5", 5.0)


def response(
    content: str | None = "hello", tool_calls: list[Any] | None = None, usage: bool = True
) -> SimpleNamespace:
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7) if usage else None,
    )


def patch_create(c: LlmClient, result: Any, seen: list[dict[str, Any]] | None = None) -> None:
    async def create(**kwargs: Any) -> Any:
        if seen is not None:
            seen.append(kwargs)
        if isinstance(result, Exception):
            raise result
        return result

    c._client.chat.completions.create = create  # type: ignore[method-assign]


async def test_text_reply_and_usage() -> None:
    c = client()
    seen: list[dict[str, Any]] = []
    patch_create(c, response(), seen)
    turn = await c.complete([{"role": "user", "content": "hi"}])
    assert (turn.text, turn.tool_calls, turn.usage.total) == ("hello", (), 18)
    assert seen[0]["model"] == "claude-opus-5-5" and "tools" not in seen[0]
    assert seen[0]["max_tokens"] == 2000


async def test_tool_calls_are_parsed_and_tools_sent() -> None:
    c = client()
    fn = SimpleNamespace(name="asset_record", arguments='{"device_id": "D"}')
    seen: list[dict[str, Any]] = []
    patch_create(c, response(None, [SimpleNamespace(id="t1", function=fn)]), seen)
    turn = await c.complete([], tools=[{"type": "function"}], max_tokens=99_999)
    assert turn.tool_calls[0].name == "asset_record" and turn.text == ""
    assert seen[0]["tools"] == [{"type": "function"}] and seen[0]["max_tokens"] == 2000


async def test_missing_usage_is_estimated() -> None:
    c = client()
    patch_create(c, response(usage=False))
    turn = await c.complete([{"role": "user", "content": "x" * 400}])
    assert turn.usage.prompt_tokens == 100 and turn.usage.total > 0


async def test_no_choices_is_unavailable() -> None:
    c = client()
    patch_create(c, SimpleNamespace(choices=[], usage=None))
    with pytest.raises(LlmUnavailable, match="no answer"):
        await c.complete([])


def make(cls: type[Exception], **attrs: Any) -> Exception:
    exc = cls.__new__(cls)
    Exception.__init__(exc, f"raw text containing {KEY}")
    for k, v in attrs.items():
        setattr(exc, k, v)
    return exc


@pytest.mark.parametrize(
    ("exc", "reason"),
    [
        (make(openai.AuthenticationError, status_code=401), "authentication failed"),
        (make(openai.APITimeoutError), "timed out"),
        (make(openai.APIConnectionError), "cannot connect"),
        (make(openai.RateLimitError, status_code=429), "rate limited"),
        (make(openai.InternalServerError, status_code=502), "gateway error 502"),
        (make(openai.OpenAIError), "unexpected model error"),
    ],
)
async def test_errors_become_fixed_reasons_without_raw_text(exc: Exception, reason: str) -> None:
    c = client()
    patch_create(c, exc)
    with pytest.raises(LlmUnavailable) as info:
        await c.complete([])
    assert reason in info.value.reason
    assert KEY not in info.value.reason and "raw text" not in info.value.reason


def test_one_retry_and_timeout_are_configured() -> None:
    c = client()
    assert MAX_RETRIES == 1 and c._client.max_retries == 1
    assert c.model == "claude-opus-5-5"


def test_estimate_counts_tool_calls_too() -> None:
    small = estimate_usage([{"content": "a"}], "")
    big = estimate_usage([{"content": "a", "tool_calls": ["x" * 400]}], "")
    assert big.prompt_tokens > small.prompt_tokens


async def test_close() -> None:
    await client().close()


class TestReviewFindingsLlm:
    """Regression tests for the U3 review (A4, A6, A8, timeout)."""

    @pytest.mark.parametrize(
        "usage",
        [
            SimpleNamespace(),
            SimpleNamespace(prompt_tokens=None, completion_tokens=None),
            SimpleNamespace(prompt_tokens=0, completion_tokens=0),
        ],
    )
    async def test_a6_empty_or_zero_usage_is_estimated(self, usage: Any) -> None:
        c = client()
        reply = response()
        reply.usage = usage
        patch_create(c, reply)
        turn = await c.complete([{"role": "user", "content": "x" * 400}])
        assert turn.usage.total > 0

    @pytest.mark.parametrize(
        "reply",
        [
            "<html><body>Sign in to the Wi-Fi</body></html>",
            SimpleNamespace(
                choices=[SimpleNamespace(message=None, finish_reason="stop")], usage=None
            ),
            SimpleNamespace(choices=None, usage=None),
        ],
    )
    async def test_a8_unreadable_replies_are_unavailable(self, reply: Any) -> None:
        c = client()
        patch_create(c, reply)
        with pytest.raises(LlmUnavailable, match=r"unreadable gateway reply|no answer"):
            await c.complete([])

    async def test_a4_object_arguments_become_json_text(self) -> None:
        c = client()
        fn = SimpleNamespace(name="asset_record", arguments={"device_id": "D"})
        patch_create(c, response(None, [SimpleNamespace(id="t1", function=fn)]))
        turn = await c.complete([])
        assert turn.tool_calls[0].arguments_json == '{"device_id": "D"}'

    def test_timeout_is_configured(self) -> None:
        assert client()._client.timeout == 5.0
