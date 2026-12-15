# NFR Design Patterns: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Design (U3)
**Answers applied**: Q1 to Q5 (NFR design plan)

| Pattern | Applied as | Meets |
|---|---|---|
| Capability boundary | `ToolRegistry` is the only path from the model to the engine: allowlist, same-device check, argument limits; refusals return as tool errors, never exceptions | U3-NFR-4, LLM06 |
| Facts before the model | The session scores the device and emits the results before any model call; the model receives them as a labeled facts message | A1, LLM09 |
| Untrusted-data envelope (Q5) | `prompts.tool_result_message` wraps every result as JSON with `untrusted_data: true`, tool name, audit reference, cut to 8,000 characters | U3-NFR-3, LLM01 |
| Bounded loop | Step, token (with a fallback count, Q1) and per-turn tool-call limits checked in one place in `AgentLoop.run` | U3-NFR-7, LLM10 |
| Sequential tool calls (Q2) | In the model's order, each emitted as call and result | FR-AGT-2 |
| Error translation at the edge (Q3) | `llm.py` turns library errors into `LlmUnavailable` with a fixed short reason | U3-NFR-8, MS-6 |
| One built-in retry | openai client `max_retries=1`, `timeout=LLM_TIMEOUT_SECS` | U3-NFR-8 |
| Output sanitizing at the last step | `printer.sanitize` strips control characters and escape sequences from every line just before writing | U3-NFR-5 |
| Single writer to the terminal | Only `chat/printer.py` writes after startup (B7) | U3-NFR-5 |
| Non-blocking input | Lines read with `asyncio.to_thread`, so the engine and model calls stay on one event loop | NFR-P-1 |
| Clean shutdown (Q4) | `quit`, end of input and Ctrl-C all end the session and close the engine | U3-NFR-11 |
| Scripted fake model | Tests inject a fake with the same `complete` signature | U3-NFR-1 |

## Not used

| Pattern | Why not |
|---|---|
| Parallel tool calls | Q2 |
| Response caching | Every question is about current evidence |
| Streaming output | Adds partial-output states to sanitize and record; answers are short |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-05 | Compliant | Command line and tool argument limits |
| SECURITY-09 | Compliant | Fixed error reasons; key never in prompts or output |
| SECURITY-11 | Compliant | MS-4 controls in dedicated modules |
| SECURITY-15 | Compliant | Model failure stops the loop with a reason |
| Others | N/A | As in `nfr-requirements.md` |

No blocking findings.
