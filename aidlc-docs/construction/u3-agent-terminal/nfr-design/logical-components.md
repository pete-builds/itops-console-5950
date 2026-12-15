# Logical Components: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Design (U3)

| Component | Location | Responsibility | NFRs |
|---|---|---|---|
| LLM client | `itops_console/llm.py` | `LlmClient.complete` over `AsyncOpenAI`; error translation; the only openai import (B2) | U3-NFR-6 to 8 |
| Tool registry | `itops_console/agent/tools.py` | Allowlist, tool schemas, same-device and argument checks, dispatch to a read-tools Protocol | U3-NFR-4 |
| Prompts | `itops_console/agent/prompts.py` | System prompt, facts message, untrusted-data wrapper | U3-NFR-3 |
| Agent loop | `itops_console/agent/loop.py` | Bounded tool loop, events, stop reasons | U3-NFR-1, 7 |
| Identity resolver | `itops_console/chat/identity.py` | Pure `decide`; resolver over the read client | TP-U3-1 |
| Chat session | `itops_console/chat/session.py` | One device conversation: score, ask, history, end | A1, A9, T5 |
| Terminal loop | `itops_console/chat/terminal.py` | `parse_command`, `TerminalChat` | T1 to T8, TP-U3-3 |
| Printer | `itops_console/chat/printer.py` | `sanitize`, `format_event`, `TerminalPrinter` (an event sink) | P1 to P4, TP-U3-2 |
| Entry point | `itops_console/main.py` (additions) and `pyproject.toml` | `run()` and the `itops-console` console script; terminal and agent wiring | B6 |
| README run section | `README.md` | How to install, set the key, start the console and run the tests | US-5.1 |
| Live smoke script | `scripts/smoke_live.py` | One real gateway question for Build and Test (S-2); not part of the test suite | U3-NFR-9 |

## Text alternative for the wiring

`main.run()` loads settings and the policy, builds U2's components and adds
the printer to the event bus, then builds the LLM client (when a key is
set), the tool registry over the read client, the agent loop and the
terminal chat. The terminal reads lines and drives one chat session per
selected device; each session uses U2's scoring service and U3's agent loop.
