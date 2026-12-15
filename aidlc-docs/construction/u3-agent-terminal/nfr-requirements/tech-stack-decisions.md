# Tech Stack Decisions: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Requirements (U3)

## New runtime dependency

| Package | Range | Latest seen | Why |
|---|---|---|---|
| openai | `>=3,<4` | 3.69.1 (PyPI, 2026-12-16) | One client for the OpenAI-compatible gateway; tool calling; `tech-env.md` chose it, and DEV-10 moves the range to the current major |

Evidence (throwaway script outside the repository, Python 3.12, openai
3.69.1): `AsyncOpenAI().chat.completions.create` still takes `tools` and
`max_tokens`, and the library still has `APIConnectionError`,
`AuthenticationError`, `APITimeoutError`, `APIStatusError` and
`RateLimitError`.

## Choices

| Choice | Decision |
|---|---|
| Agent loop | Hand-written, about 100 lines (FR-AGT-6); no agent framework |
| Terminal input | `asyncio` reading standard input in a worker thread (`asyncio.to_thread(sys.stdin.readline)`), so the event loop is never blocked; no terminal UI library (FR-CHAT-1) |
| Test model | A scripted fake that returns preset turns and records the messages it received |

## Considered and not chosen

| Option | Why not |
|---|---|
| `openai<2` | Two majors behind; would lock the project to an old client |
| `anthropic` SDK | Prohibited by `tech-env.md`: ties the product to one provider |
| LangChain, LangGraph and similar | Prohibited: they hide the loop the product must show and audit |
| prompt_toolkit, Textual, Rich | FR-CHAT-1 asks for a plain line-by-line prompt; fewer dependencies |
