# NFR Requirements Plan: U3 Agent and terminal chat

**Stage**: CONSTRUCTION: NFR Requirements (U3)
**Created**: 2026-12-16
**Inputs**: U3 functional design (approved 2026-12-16), U1 and U2 NFR
decisions, `requirements.md` 4.1, 4.5 (SEC-REQ-15, OWASP LLM controls),
openai 3.69.1 checked with a throwaway script (functional design Q10)
**Depth**: light

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved functional design
- [x] 2. Assess each NFR category for the agent and terminal
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-requirements.md` and `tech-stack-decisions.md`
- [x] 5. User approval at the gate (2026-12-16, "approved, continue to NFR design")

## Questions

### Q1. openai client version
A) `openai>=3,<4` (3.69.1), the only module importing it is `llm.py`
   (architecture rule B2), async client
B) `<2` as in `tech-env.md`
C) Other

[Answer]: A (recommended, approved at the gate). Deviation recorded as
DEV-10 and carried back to the requirements after Code Generation.

### Q2. Retries for model calls
A) The client's built-in retry is set to one retry, which the library
   applies only to connection errors, 408, 429 and 5xx; anything else is
   reported at once as "model unavailable: <reason>"
B) No retries
C) Default (two retries)

[Answer]: A (recommended, approved at the gate). One retry absorbs a single
gateway hiccup during a live demo without hiding a real outage.

### Q3. Time and size limits per model call
A) Timeout `LLM_TIMEOUT_SECS` (60 s) per call; at most 2,000 completion
   tokens per call; the per-question limits from settings still apply
B) No per-call cap
C) Other

[Answer]: A (recommended, approved at the gate). LLM10 (unbounded
consumption).

### Q4. Sampling settings
A) Leave temperature and other sampling at the provider's defaults; the
   repeatable parts (scores, catalog, device choice) are computed by code
B) Temperature 0
C) Other

[Answer]: A (recommended, approved at the gate). Repeatability of the facts
does not depend on the model; fewer parameters means fewer gateway
compatibility surprises.

### Q5. Performance targets
A) Console overhead per tool call (registry check, engine call, events)
   under 50 ms; a typical question answered within 60 s on the gateway,
   measured once live in Build and Test; no timing tests in CI
B) Timed CI tests
C) Other

[Answer]: A (recommended, approved at the gate).

### Q6. Coverage and tests
A) At least 90% line coverage of U3 modules; every agent-loop exit
   (answered, step limit, token limit, model unavailable) tested with a
   scripted fake model; no unit test calls a real model; one live smoke
   test against the gateway (risk S-2) in Build and Test when a key is
   present
B) Live model calls in the test suite
C) Other

[Answer]: A (recommended, approved at the gate).

### Q7. Architecture rules from U3
A) Enforce B2 for openai (only `llm.py`), B7 (only `chat/printer.py`
   writes to the terminal after startup; `main.py` may print startup
   errors and the banner; `events.py` keeps its stderr fallback for a
   failing log sink), and an adapted B4: nothing under `agent/` imports
   `mcp/clients.py` directly; the registry receives a read-tools Protocol.
   Each with a control
B) Rely on review
C) Other

[Answer]: A (recommended, approved at the gate).
