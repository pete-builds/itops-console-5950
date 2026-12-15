# NFR Design Plan: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Design (U2)
**Created**: 2026-12-16
**Inputs**: U2 NFR requirements and tech-stack decisions (approved
2026-12-16), U2 functional design

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved NFR requirements
- [x] 2. Evaluate the five mandatory categories
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-design-patterns.md` and `logical-components.md`
- [x] 5. User approval at the gate (2026-12-16, "approved")

## Category evaluation

| Category | Applies? | Evidence |
|---|---|---|
| Resilience patterns | Yes, lightly | Engine calls can fail or hang once a real engine is used (U2-NFR-3); Q1, Q2 |
| Scalability patterns | No | One technician, 22 devices (U2 NFR "Not applicable") |
| Performance patterns | Lightly | U2-NFR-7 targets are met without caching; Q4 |
| Security patterns | Yes | Redaction, validation at the boundary, file permissions (U2-NFR-4 to 6) |
| Logical components | Yes | Composition root, event bus, sinks, client, adapter, demo engine; no queue, cache or circuit breaker |

## Questions

### Q1. Engine call timeout and retries
A) Every engine call is wrapped in a 10-second timeout; a timeout raises
   `EngineUnavailable`. No automatic retry: the technician sees the error
   and can ask again
B) Retry three times with backoff
C) Other

[Answer]: A (recommended, approved at the gate). Reads are cheap to repeat
by hand, and silent retries would hide an engine problem from the person.

### Q2. A sink that fails
A) The bus calls each sink inside its own error guard; a failure is logged
   once per sink at ERROR (to stderr if the log sink itself failed) and the
   other sinks still receive the event; the failing sink stays registered
B) Stop the console
C) Other

[Answer]: A (recommended, approved at the gate). E6 in the business rules;
the terminal must keep working when the disk is full.

### Q3. Time in U2
A) A `Clock` callable is passed in at the composition root; only `main.py`
   uses the real clock; tests pass a fixed clock
B) Modules call `datetime.now` directly
C) Other

[Answer]: A (recommended, approved at the gate). Keeps the fleet ages and
transcripts testable and repeatable.

### Q4. Caching evidence
A) None: every scoring fetches fresh evidence (same reason as U1's Q1)
B) Cache per session
C) Other

[Answer]: A (recommended, approved at the gate).

### Q5. Sync or async sinks
A) Sinks are synchronous (small local writes) and run inside the event
   loop; the bus has no queue
B) Background writer task with a queue
C) Other

[Answer]: A (recommended, approved at the gate). A queue would add a
shutdown path that can lose the last records.
