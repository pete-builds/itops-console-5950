# Code Generation Plan: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: Code Generation (U3)
**Created**: 2026-12-16
**This plan is the single source of truth for U3 code generation.**

## Unit context

- **Workspace root**: `/Users/ps959/code/itops-console`; package
  `itops_console/` (new subpackages `agent/` and `chat/`); never
  `aidlc-docs/`
- **Design inputs (approved 2026-12-16)**: `u3-agent-terminal/functional-design/`
  (T1 to T8, A1 to A10, P1 to P4; terminal loop; one question; MS-4
  controls; TP-U3-1 to 3), `nfr-requirements/` (U3-NFR-1 to 11, openai 3),
  `nfr-design/`
- **Stories**: US-1.1, US-1.2, US-1.11, US-1.12, US-1.13, MS-4; completes
  US-5.1 (README run section)
- **Depends on**: U1 (`DeviceReport`), U2 (read client, scoring service,
  event bus, settings, composition root). **Used by**: Build and Test
- **Review before the code gate**: Codex if its limit has reset, otherwise
  an independent fresh-context reviewer

## Steps

### Setup
- [x] Step 1. `pyproject.toml`: add `openai>=3,<4`; console script
  `itops-console = "itops_console.main:run"`; refresh `uv.lock`

### Business logic generation
- [x] Step 2. `itops_console/llm.py`: `LlmClient`, `ToolCall`,
  `TokenUsage`, `ModelTurn`, `LlmUnavailable` with fixed reasons (NFR
  design Q3), one retry, timeout, 2,000-token cap
- [x] Step 3. `itops_console/agent/prompts.py`: system prompt (FD Q6),
  facts message, untrusted-data wrapper (A5)
- [x] Step 4. `itops_console/agent/tools.py`: allowlist, schemas, registry
  with same-device and argument checks (A2 to A4)
- [x] Step 5. `itops_console/agent/loop.py`: bounded loop, events, stop
  reasons, fallback token count (A6 to A9)
- [x] Step 6. `itops_console/chat/identity.py`: `decide` and the resolver
  (T3)
- [x] Step 7. `itops_console/chat/printer.py`: `sanitize`, `format_event`,
  `TerminalPrinter` (P1 to P4)
- [x] Step 8. `itops_console/chat/session.py`: one device conversation
  (T5 to T7, A1, A9)
- [x] Step 9. `itops_console/chat/terminal.py`: `parse_command`,
  `TerminalChat` (T1 to T8)
- [x] Step 10. `itops_console/main.py`: printer sink, LLM client, registry,
  loop, terminal wiring; `run()` with clean shutdown (NFR design Q4)

### Unit testing
- [x] Step 11. `tests/support/fake_llm.py`: scripted fake model
- [x] Step 12. `tests/agent/test_llm.py`: error translation with a fake
  HTTP transport (no network)
- [x] Step 13. `tests/agent/test_tools_prompts_loop.py`: registry refusals,
  wrapper, every loop exit, limits, history
- [x] Step 14. `tests/agent/test_chat.py`: commands, identity, printer,
  sessions, scoring-only mode, end to end with the demo engine and the fake
  model; MS-4 injection test; MS-6 key search; TP-U3-1 to 3
- [x] Step 15. `tests/architecture/`: B2 for openai, B7, adapted B4, each
  with a control

### Documentation and deployment artifacts
- [x] Step 16. `README.md`: "Run the product" section (install uv, clone,
  `uv sync --locked`, copy `.env.example`, getting a gateway key, start
  with `uv run itops-console`, a sample session, run the tests)
- [x] Step 17. `scripts/smoke_live.py`: one real question against the
  gateway for Build and Test (S-2); refuses to run without a key
- [x] Step 18. `aidlc-docs/construction/u3-agent-terminal/code/code-summary.md`

### Verification
- [x] Step 19. Run every gate locally and record real results; a scripted
  end-to-end terminal session through the console script with the fake
  model
- [x] Step 20. Review (Codex, or independent reviewer); findings presented
  at the gate

## Story traceability

| Story | Steps |
|---|---|
| US-1.1 Identify a device | 6, 9, 14 |
| US-1.2 Scoring runs as soon as the device is known | 8, 7, 14 |
| US-1.11 Explanation with evidence | 3, 4, 5, 13 |
| US-1.12 Recommendation from the catalog | 3, 4, 13 |
| US-1.13 Bounded agent and model outages | 2, 5, 8, 12, 13 |
| MS-4 Prompt injection through device data | 3, 4, 7, 14 |
| US-5.1 Clean clone to working demo | 1, 10, 16 |

## Estimated scope
20 steps; about 900 lines of application code and 800 lines of tests.
