# Code Summary: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: Code Generation (U3)
**Plan**: `aidlc-docs/construction/plans/u3-agent-terminal-code-generation-plan.md`
**Generated**: 2026-12-16

## Files created or changed (application code at the workspace root)

| File | Design source | What it does |
|---|---|---|
| `pyproject.toml`, `uv.lock` | NFR Q1 | Adds `openai>=3,<4`; console script `itops-console` |
| `itops_console/llm.py` | NFR design Q1, Q3 | `LlmClient.complete` with tools, 2,000-token cap, one retry, timeout; fixed error reasons; usage estimate fallback |
| `itops_console/agent/prompts.py` | FD Q6, A5 | System prompt, fixed-facts message, untrusted-data envelope (8,000 characters) |
| `itops_console/agent/tools.py` | A2 to A4 | Allowlist of 8 read tools, OpenAI schemas, same-device and argument checks; refusals returned as data |
| `itops_console/agent/loop.py` | A6 to A9 | Hand-written bounded loop: steps, tokens, 8 calls per turn, sequential calls, events, stop reasons |
| `itops_console/chat/identity.py` | T3 | Pure `decide`, resolver over the read client |
| `itops_console/chat/printer.py` | P1 to P4 | `sanitize`, `format_event`, `TerminalPrinter` (outcomes in words, 300-character previews) |
| `itops_console/chat/session.py` | T5 to T7, A1, A9 | One device conversation: start (session, selection, scoring), ask with history, end |
| `itops_console/chat/terminal.py` | T1 to T8 | `parse_command`, threaded stdin reader, `TerminalChat` |
| `itops_console/main.py` (additions) | Logical components | `build_chat`, `main_async` (banner, exit codes), `run` with clean Ctrl-C |
| `README.md` | US-5.1 | "Run the product": install, configure the gateway key, start, sample session, devices to try, tests |
| `scripts/smoke_live.py` | S-2 | One live question for Build and Test; exits non-zero unless the agent answered after using a tool |

## Tests added for U3

| File | Tests | Covers |
|---|---|---|
| `tests/agent/test_llm.py` | 13 | Response parsing, tool calls, token cap, usage estimate, six fixed error reasons (no raw text or key), retry setting |
| `tests/agent/test_tools_prompts_loop.py` | 21 | Allowlist, eight refusal cases never reaching the engine, prompt rules, envelope, every loop exit, 8-call cap, refusals reported to the model |
| `tests/agent/test_chat.py` | 27 | Command parsing, TP-U3-1 to 3, sanitizing, printer, full runs through `main_async` with the demo engine: scoring-only mode, pick-lists, agent end to end with transcript, MS-4 injection, MS-6 key search, model outage, startup failure |
| `tests/architecture/test_rules_b4_b7.py` | 28 | B2 for openai, adapted B4, B7, with controls |

## Results of the local run (2026-12-16, plan step 19)

| Gate | Result |
|---|---|
| `ruff check .`, `ruff format --check .` | Clean (58 files) |
| `mypy` (29 source files) | No issues |
| `pytest --cov`, profile `ci`, Hypothesis database deleted, run twice | 432 passed both times; 98% coverage overall; U3 modules 90% to 100% (target 90%) |
| `pip-audit --skip-editable` | No known vulnerabilities found |
| gitleaks over the working tree | No leaks found |
| `uv run itops-console` with piped input, scoring-only mode | Device list, pick by number, free text, pick-list, scores in words, "no model is configured", clean exit |

The live model has not been called yet: that is the S-2 smoke test in
Build and Test, which needs a gateway key on the demo laptop.

## Problems found during generation and fixed inside the approved design

- openai 3 uses a new HTTP library (`httpx2`), so the injectable HTTP client
  planned for tests was dropped; tests replace the client's call instead,
  with no network.
- The first transcript line was `device_selected`, not `session_started`
  (business-logic-model section 2 order). Selection is now recorded inside
  the session, after it starts.
- The technician's own question was printed twice; it is now recorded in the
  transcript and not echoed.

## Review before the code gate (plan step 20)

Codex was still at its usage limit. An independent fresh-context reviewer
reported 12 findings. The user's reply at the gate ("i don't have the .env
keep moving") named neither option; it was taken as the recommendation shown
(Request Changes, fix all 12), as recorded in audit.md. Design text was
updated first (business-rules.md A4 to A8, P1, T6, new T9), then only the
affected code and tests were regenerated.

| Finding | Fix | Test |
|---|---|---|
| Empty usage counted as 0 tokens (A6) | Estimate whenever usage is missing or zero | Three usage shapes |
| Unscorable device announced as selected (T6) | "Selected" emitted only after scoring succeeds | Engine refusal: no "Selected", no `device_selected` in the transcript |
| Text with tool calls not printed (A7) | Printed under the step line | Printer test |
| Device text inside the fixed facts (A5, LLM01) | Facts message split: computed values fixed; hostname, OS, reasons, details, advisories in an untrusted-data section; system prompt rule 1 updated | Injected hostname absent from the fixed part; planted regression fails the test |
| Model text could imitate console lines (P1, MS-4) | Every model line printed with `agent| ` | Fake console line stays prefixed; planted regression fails the test |
| HTML or null-message reply crashed the run (A8) | Unreadable replies become "unreadable gateway reply" | Three malformed replies |
| Object tool arguments crashed the loop (A4) | Serialized in `llm.py`; registry refuses non-text and catches type errors | Both paths |
| Other exceptions ended the run (T9) | Fixed message, details logged at ERROR, chat continues | Planted error, next command still works |
| B4 checker gaps | Relative imports, `from fastmcp import`, `from itops_console import mcp` caught | Four new controls |
| B7 checker gaps | `from sys import stdout` caught; main.py no longer exempt (goodbye goes through the printer) | Two new controls |
| Timeout never asserted | Asserted | `test_timeout_is_configured` |
| Fake model hid extra calls | Fake records an overrun, which every full-run test asserts against | All full-run tests |

## Results after the changes (2026-12-16)

| Gate | Result |
|---|---|
| `ruff check .`, `ruff format --check .`, `mypy` (29 files) | Clean |
| `pytest --cov`, profile `ci`, Hypothesis database deleted, run twice | 452 passed both times; 98% coverage; U3 modules 90% to 99% |
| Controls | `agent| ` prefix removed: the P1 test fails. Hostname put back into the fixed facts: the A5 test fails. Both restored |
| `pip-audit --skip-editable` | No known vulnerabilities found |
| gitleaks over the working tree | No leaks found |
