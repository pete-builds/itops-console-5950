# Code Generation Plan: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Code Generation (U2)
**Created**: 2026-12-16
**This plan is the single source of truth for U2 code generation.**

## Unit context

- **Workspace root**: `/Users/ps959/code/itops-console`; package
  `itops_console/` plus a separate top-level package `demo_engine/`
  (NFR design: B2); never `aidlc-docs/`
- **Design inputs (approved 2026-12-16)**: `u2-platform-engine/functional-design/`
  (S1 to S5, E1 to E6, D1 to D7, C1 to C5; the fleet table; the tool list;
  TP-U2-1 to 3), `nfr-requirements/` (U2-NFR-1 to 10), `nfr-design/`
- **Stories**: US-4.2, US-5.1 (partial: settings and refusal messages; the
  README run section comes with U3), US-5.3, US-5.6, MS-6; contributes to
  US-1.1, US-1.2, US-1.3, MS-4
- **Depends on**: U1 (`parse_policy`, `score_device`, evidence types).
  **Used by**: U3
- **Review before the code gate**: Codex if its usage limit has reset
  (20:16 local), otherwise an independent fresh-context reviewer; findings
  presented at the gate

## Steps

### Setup
- [x] Step 1. `pyproject.toml`: add fastmcp `>=4,<5` and python-dotenv
  `>=1,<2` (runtime), pytest-asyncio `>=1,<2` (dev), `asyncio_mode = "auto"`,
  wheel packages `itops_console` and `demo_engine`, mypy over both
  packages; refresh `uv.lock`
- [x] Step 2. `.env.example`: every variable from `domain-entities.md`, no
  values

### Business logic generation
- [x] Step 3. `itops_console/settings.py` (S1 to S5)
- [x] Step 4. `itops_console/events.py` (event kinds, bus with redaction
  and sink isolation; E1, E2, E6)
- [x] Step 5. `itops_console/transcript.py` (records, round trip,
  append-only writer with 0700/0600; E3, E4)
- [x] Step 6. `itops_console/logs.py` (JSON formatter, redacting filter,
  rotation, quiet libraries, `LogSink`; E5, NFR Q7)
- [x] Step 7. `itops_console/mcp/evidence.py` (`EngineEvidence`,
  `to_device_evidence`; C2)
- [x] Step 8. `itops_console/mcp/clients.py` (`ReadClient`, typed results,
  10-second timeout, error translation; C1)
- [x] Step 9. `itops_console/scoring.py` (`ScoringService`; C4)
- [x] Step 10. `itops_console/main.py` (`startup` and `build`; C5, B6)

### Demo engine generation
- [x] Step 11. `demo_engine/fleet.py`: the 22 fixture devices from the fleet
  table, written in days, with `materialize(start)`; catalog entries
- [x] Step 12. `demo_engine/server.py`: fastmcp server with the 12 read
  tools, D2 to D6, audit list

### Unit testing
- [x] Step 13. `tests/support/fakes.py` (fixed clock, recording sink)
- [x] Step 14. `tests/unit/test_settings.py`, `test_events.py`,
  `test_transcript.py` (including TP-U2-1, TP-U2-2), `test_logs.py`
- [x] Step 15. `tests/mcp/test_evidence.py`, `test_clients.py`,
  `test_demo_engine.py` (tools, resolution rule, audit refs, refusals,
  TP-U2-3, no terminal noise)
- [x] Step 16. `tests/mcp/test_fleet_scoring.py`: every fixture device
  scores to its expected status (U2-NFR-1); MS-4 notes never change a score
- [x] Step 17. `tests/unit/test_scoring_and_startup.py`: scoring events,
  unreadable evidence, startup failures (U2-NFR-3); MS-6 search of
  transcripts and logs for the key
- [x] Step 18. `tests/architecture/`: B2, B6, B8 with controls

### Summary and verification
- [x] Step 19. `aidlc-docs/construction/u2-platform-engine/code/code-summary.md`
- [x] Step 20. Run every gate locally (ruff, format, mypy, pytest with
  coverage, pip-audit, gitleaks) and record real results; one measurement
  of startup and per-device scoring time (U2-NFR-7)
- [x] Step 21. Review (Codex, or independent reviewer if Codex is still
  limited); findings presented at the gate

## Story traceability

| Story | Steps |
|---|---|
| US-4.2 Complete, append-only records | 5, 14 |
| US-5.1 Clean clone (settings refusals) | 2, 3, 10, 14, 17 |
| US-5.3 A demo fleet that never goes stale | 11, 15, 16 |
| US-5.6 Model and limits configured | 2, 3, 14 |
| MS-6 Fishing for secrets | 4, 6, 14, 17 |
| US-1.2, US-1.3 (U2 part) | 9, 11, 16 |
| MS-4 (U2 part) | 11, 16 |

## Estimated scope
21 steps; about 1,100 lines of application code (including about 450 of
fixtures) and 900 lines of tests.
