# Business Rules: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: Functional Design (U3)
**Answers applied**: Q1 to Q10 (functional design plan)

## T. Terminal commands and device identity

| ID | Rule | Source |
|---|---|---|
| T1 | Commands: `devices`, a bare number, `device <text>`, `help`, `quit`; anything else is a question; blank lines are ignored; input lines are limited to 2,000 characters | Q1, FR-CHAT-1 |
| T2 | `devices` prints in-scope devices as a numbered list (1-based) and remembers it for picking | FR-DEV-1 |
| T3 | `device <text>`: one candidate selects it and says which; several print a numbered pick-list and select nothing; none says "no device matches" | FR-DEV-2, US-1.1 |
| T4 | A number outside the last list says so and selects nothing; with no list yet it says to run `devices` | US-1.1 |
| T5 | Selecting a device ends the current session (if any), starts a new one, and scores the device at once, printing each result | Q4, FR-DEV-3, US-1.2 |
| T6 | A device that cannot be scored (engine refusal, unreadable evidence) is reported and not selected; "selected" is announced and recorded only after scoring succeeds (change 2026-12-16, review finding) | U2 C3 |
| T7 | A question with no device selected says to pick one first; in scoring-only mode a question says "no model is configured" without calling anything | Q9 |
| T8 | `quit` or end of input ends the session and closes the transcript | FR-TRN-1 |
| T9 | Any unexpected error while handling a line prints one fixed message ("something went wrong; details are in the log"), is logged at ERROR with its details, and the chat continues (change 2026-12-16, review finding) | SEC-REQ-12 |

## A. Agent

| ID | Rule | Source |
|---|---|---|
| A1 | The first messages of a session are the system prompt and the scoring facts; the model never decides pass or fail | FR-DEV-3, FR-AGT-1 |
| A2 | Only allowlisted tools are offered; a call to any other name is refused with a tool error | Q2, LLM06 |
| A3 | Per-device tools must name the selected device; another device ID is refused | Q3 |
| A4 | Tool arguments must be a JSON object, at most 2,000 characters; arguments the gateway sends as an object are serialized first; anything else (wrong type, invalid JSON) is refused as a tool error and never raises (change 2026-12-16, review finding) | SEC-REQ-6 |
| A5 | Tool results reach the model wrapped as untrusted data and cut to 8,000 characters. In the facts message, only values computed by code (device ID, status, class and its source, stopped reporting, each check's outcome) are fixed facts; every string that carries device data (hostname, OS text, reasons, details, advisory text) is in a separate untrusted-data section (change 2026-12-16, review finding) | Q7, LLM01 |
| A6 | Token use is the gateway's reported usage, or the character estimate whenever either usage number is missing (change 2026-12-16, review finding). Limits: `AGENT_MAX_STEPS` model calls and `AGENT_MAX_TOKENS` tokens per question; at most 8 tool calls executed per model turn (extra calls get a "too many tool calls" error); reaching a limit stops the loop and says which | Q5, FR-AGT-5 |
| A7 | Every model turn (including any text that accompanies tool calls), tool call and tool result is emitted as an event and printed (change 2026-12-16, review finding) | FR-AGT-2 |
| A8 | `LlmUnavailable` stops the loop with "model unavailable: <reason>"; the scores stay shown. A reply the console cannot read (not a chat completion, no message) is `LlmUnavailable("unreadable gateway reply")` (change 2026-12-16, review finding) | Q9, FR-LLM-3 |
| A9 | The history for the device keeps the question, the model's turns and tool results, so follow-ups work; a new device starts empty | Q4 |
| A10 | The model's text is shown as text only; it is never run, parsed into commands, or turned into a plan | LLM05 |

## P. Printing

| ID | Rule | Source |
|---|---|---|
| P1 | Every printed string is sanitized: control characters and ANSI escape sequences removed, except newline and tab. Every line of model text is printed with the prefix `agent| `, so model output can never look like a console line (change 2026-12-16, review finding) | Q8, MS-4 |
| P2 | Tool results print their first 300 characters; the transcript keeps the whole result | Q8 |
| P3 | Scoring results print one line per check: check, outcome in words, reason, then any advisory | US-1.2, NFR-A-3 (words, not color) |
| P4 | Only the printer writes to the terminal after startup (architecture rule B7) | B7 |
