# Business Rules: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Functional Design (U2)
**Answers applied**: Q1 to Q11 (functional design plan)

## S. Settings

| ID | Rule | Source |
|---|---|---|
| S1 | Values come from the process environment first, then `.env` (read with `dotenv_values`, never exported) | Q1, US-5.6 |
| S2 | Every problem is collected, including the cross-checks (base URL with a key, policy file present), then one `SettingsError` lists them all, each naming the variable and the rule, never the value (change 2026-12-16, review finding) | US-5.1, MS-6 |
| S3 | No `LLM_API_KEY`: start in scoring-only mode and say so once at startup | Q2, FR-LLM-3 |
| S4 | `LLM_BASE_URL` must be `https://` when a key is set | SEC-REQ-13 |
| S5 | `secret_values(settings)` returns the key's value (if any) for the redactors only | SEC-REQ-10 |

## E. Events, redaction and records

| ID | Rule | Source |
|---|---|---|
| E1 | Every step a person or the agent takes is emitted as one event; sinks receive it in fixed order: transcript, log, terminal | FR-AGT-2, FR-TRN-1 |
| E2 | Before any sink sees an event, every string in `data` has each secret value replaced by `[redacted]` | SEC-REQ-10, MS-6 |
| E3 | Events with a session ID are written to that session's transcript; events without one (startup) go to the log only | FR-TRN-1 |
| E4 | Transcript files are opened in append mode only; no code path rewrites or deletes them; writing a record then reading the line back gives an equal record | FR-TRN-3, TST-PBT-3 |
| E5 | Log lines are JSON with `timestamp`, `level`, `session_id`, `message`, `kind`; rotated at midnight, 90 kept | Q10, SEC-REQ-11 |
| E6 | A sink that fails (disk full) does not stop the others; the failure is written once to the log at ERROR, and to stderr only when the log sink itself is the one failing (change 2026-12-16, review finding) | SEC-REQ-12 |

## D. Demo engine

| ID | Rule | Source |
|---|---|---|
| D1 | Read-only: no tool changes the fleet; there is no act tool | FR-REM-3, scope change |
| D2 | Only devices with TDX status `active` appear in `list_devices`; `inactive` and `absent` appear in `list_inactive_devices` | FR-SCOPE-1, FR-SCOPE-2 |
| D3 | `resolve_device`: text trimmed, then 1 to 100 characters, longer text refused rather than cut (change 2026-12-16, review finding); exact case-insensitive match on device ID, hostname, serial; substring on assigned person; every match returned with `matched_on` | Q6, FR-DEV-2 |
| D4 | Unknown device ID in any per-device tool: a tool error "no device with that ID" (surfaced verbatim as `EngineRefusal`) | FR-EXE-1 analogue |
| D5 | Fixture ages are days before the engine's start time (Q5); the console scores with the real current time | FR-DEMO-2 |
| D6 | Every tool call appends an `AuditEntry` before anything else, including calls that are then refused; its `audit_ref` is returned with a successful result (change 2026-12-16, review finding) | Q8, NFR-Q-7 |
| D7 | Fixture data is invented: no real hostnames, serial numbers or people | SEC-REQ-13, tech-env |

## C. Client, adapter and scoring

| ID | Rule | Source |
|---|---|---|
| C1 | The read client returns typed results or raises `EngineUnavailable`, `EngineRefusal` (server text verbatim) or `EvidenceShapeError`; a missing or malformed list in a result is `EvidenceShapeError`, never an empty list or a raw validation error (change 2026-12-16, review finding) | C6 |
| C2 | The adapter is strict: timestamps only as ISO 8601 text with a UTC offset (no numbers), booleans only as booleans, numbers only as numbers (change 2026-12-16, review finding); it accepts only timestamps with a UTC offset, converts them to UTC, and refuses unknown fields and unknown enum values (Q7) | C8 |
| C3 | Unreadable evidence means the device is not scored; an `engine_error` event says so (Q7) | Q7 |
| C4 | `ScoringService.score_device` emits `scoring_started`, fetches, adapts, reads the clock once, calls U1's `score_device`, emits `scoring_result` with the status and every check's outcome and reason, and returns the report | FR-DEV-3, US-1.2 |
| C5 | Startup: settings, policy (U1 `parse_policy`), log and transcript directories, engine connect and one `list_devices`; any failure, including an unreadable result or a directory that cannot be used, stops startup with its reason (Q11) (change 2026-12-16, review finding) | FR-POL-1, open item 9 |

## L. Record permissions (added 2026-12-16, review finding)

| ID | Rule | Source |
|---|---|---|
| L1 | Log and transcript files are created 0600, including the new file at each nightly rotation; an existing file is set to 0600 when opened | NFR Q4, SEC-REQ-13 |
| L2 | The console sets 0700 only on a directory it creates; an existing directory named in settings is used as it is | Review finding (LOG_DIR=. must not lock the repository) |
| L3 | Replacing log handlers closes the old ones first | Reliability |
