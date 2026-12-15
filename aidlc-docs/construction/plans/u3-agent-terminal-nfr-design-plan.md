# NFR Design Plan: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Design (U3)
**Created**: 2026-12-16
**Inputs**: U3 NFR requirements and tech-stack decisions (approved
2026-12-16), U3 functional design

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved NFR requirements
- [x] 2. Evaluate the five mandatory categories
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-design-patterns.md` and `logical-components.md`
- [x] 5. User approval at the gate (2026-12-16, "approved, continue to code generation")

## Category evaluation

| Category | Applies? | Evidence |
|---|---|---|
| Resilience patterns | Yes | Gateway calls fail or slow down (U3-NFR-8); Q3, Q4 |
| Scalability patterns | No | One technician (U3 NFR "Not applicable") |
| Performance patterns | Lightly | Overhead target is met by plain sequential calls (Q2) |
| Security patterns | Yes | LLM01, LLM02, LLM05, LLM06 controls (U3-NFR-3 to 6) |
| Logical components | Yes | Client, registry, loop, prompts, session, resolver, terminal, printer; no queue or cache |

## Questions

### Q1. Counting tokens
A) Use the usage numbers the gateway returns; if a response has none, count
   the characters of the request and reply divided by 4, so the token limit
   can never be skipped by a missing field
B) Trust the usage field only
C) Other

[Answer]: A (recommended, approved at the gate). Fails safe for LLM10.

### Q2. Several tool calls in one turn
A) Run them one after another in the order the model gave, so the terminal
   and transcript show a clear sequence
B) Run them in parallel
C) Other

[Answer]: A (recommended, approved at the gate). The engine answers in about
1 ms; order matters more than speed for an audit trail.

### Q3. Turning library errors into one message
A) `llm.py` maps each openai error to `LlmUnavailable` with a short reason:
   "cannot connect", "authentication failed (check LLM_API_KEY)", "timed
   out", "rate limited", "gateway error <status>"; never the raw exception
   text, which can echo request details
B) Show the raw error
C) Other

[Answer]: A (recommended, approved at the gate). MS-6.

### Q4. Stopping the console
A) `quit`, end of input or Ctrl-C ends the current session (transcript
   closed with `session_ended`), closes the engine session and exits with a
   one-line goodbye; no traceback
B) Default Python behavior
C) Other

[Answer]: A (recommended, approved at the gate).

### Q5. Where untrusted data is labeled
A) Only `agent/prompts.py` builds what the model sees: the facts message and
   each tool-result wrapper (JSON envelope, `untrusted_data: true`, 8,000
   characters). The loop and registry never build prompt text themselves
B) Each module formats its own text
C) Other

[Answer]: A (recommended, approved at the gate). One place to review for
LLM01.
