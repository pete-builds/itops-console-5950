# NFR Design Patterns: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Design (U2)
**Answers applied**: Q1 to Q5 (NFR design plan)

| Pattern | Applied as | Meets |
|---|---|---|
| Composition root | `main.build()` creates every shared component once and wires them explicitly; no module-level instances (B6) | Testability, U2-NFR-8 |
| Ports by Protocol | `Clock`, `EventSink` and the read client's methods are Protocols or callables, so tests swap in a fixed clock, a recording sink and fakes | U2-NFR-2 |
| Fail-closed startup | Settings, policy, engine connect and first device list run in order; the first failure stops startup with its reason and nothing else runs | U2-NFR-3, SECURITY-15 |
| Per-call timeout, no retry (Q1) | `asyncio.timeout(10)` around each client call; timeout or transport failure becomes `EngineUnavailable` | U2-NFR-3 |
| Error translation at the edge | The read client turns fastmcp errors into `EngineUnavailable` or `EngineRefusal` (server text verbatim); the adapter turns validation errors into `EvidenceShapeError` | C1, C2 |
| Redact once, at the bus | `EventBus.emit` replaces every secret value in every string of the event data before any sink runs; the log formatter has a second redacting filter for library log records | U2-NFR-4, MS-6 |
| Sink isolation (Q2) | Each sink call is guarded; one failure is reported once and never blocks the others | E6, U2-NFR-3 |
| Append-only records | `TranscriptWriter` opens files with `"a"` only; directories 0700 and files 0600 via `os.open` flags | U2-NFR-6, FR-TRN-3 |
| Quiet libraries (NFR Q7) | fastmcp and httpx loggers: WARNING and above, to the JSON log file only; propagation to the terminal off | U2-NFR-9 |
| Validate at the boundary | `EngineEvidence` (pydantic, `extra="forbid"`, timezone-aware timestamps) is the only way engine data enters the core | U2-NFR-5 |
| Relative fixtures | The demo fleet stores ages in days; `materialize(start)` turns them into timestamps | TP-U2-3, FR-DEMO-2 |

## Not used

| Pattern | Why not |
|---|---|
| Retries, circuit breaker | Q1 |
| Evidence cache | Q4 |
| Writer queue | Q5 |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-03 | Compliant | JSON logs with session ID and kind |
| SECURITY-05 | Compliant | Boundary models for settings and evidence |
| SECURITY-09 | Compliant | Redaction at the bus; generic error text |
| SECURITY-10 | Compliant | Capped, locked dependencies |
| SECURITY-13 | Compliant | Append-only records, owner-only permissions |
| SECURITY-14 | Compliant (adapted) | Engine errors at WARNING, shown once |
| SECURITY-15 | Compliant | Fail-closed startup, per-call timeout |
| Others | N/A | As in `nfr-requirements.md` |

No blocking findings.
