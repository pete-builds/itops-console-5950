# Code Summary: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Code Generation (U2)
**Plan**: `aidlc-docs/construction/plans/u2-platform-engine-code-generation-plan.md`
**Generated**: 2026-12-16

## Files created or changed (application code at the workspace root)

| File | Design source | What it does |
|---|---|---|
| `pyproject.toml`, `uv.lock` | tech-stack-decisions.md | Adds fastmcp, python-dotenv, pytest-asyncio; packages `itops_console` and `demo_engine` |
| `.env.example` | domain-entities.md | Every variable, no values; empty key means scoring-only mode |
| `itops_console/settings.py` | S1 to S5 | `Settings`, `load_settings` (environment wins over `.env`), every problem named without values, `secret_values` |
| `itops_console/events.py` | E1, E2, E6 | Event kinds, `EventBus` with redaction before any sink and per-sink error isolation |
| `itops_console/transcript.py` | E3, E4 | JSON Lines records, round trip, append-only writer, 0700 directory, 0600 files, 16-hex session IDs only |
| `itops_console/logs.py` | E5, NFR Q7 | JSON log lines, redacting filter, midnight rotation with 90 kept, library loggers kept off the terminal |
| `itops_console/mcp/evidence.py` | C2, C3 | Strict boundary model for engine evidence (unknown fields refused, timestamps must carry an offset), conversion to UTC core evidence |
| `itops_console/mcp/clients.py` | C1, NFR design Q1 | `ReadClient` over any fastmcp transport, 10-second timeout, `EngineUnavailable` and verbatim `EngineRefusal` |
| `itops_console/scoring.py` | C4 | Fetch, adapt, score with the real time, record `scoring_started` and `scoring_result` |
| `itops_console/main.py` | C5, B6 | `load_configuration`, `build`, `start`, `stop`; fail-closed startup |
| `demo_engine/fleet.py` | Fleet table, D5, D7 | 22 invented devices written in days, the four-entry catalog, `materialize(start)` |
| `demo_engine/server.py` | Tool list, D1 to D6 | Read-only fastmcp server, 12 tools, free-text rule, audit list with references |

## Tests added for U2

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_settings.py` | 12 | S1 to S5, `.env.example` completeness |
| `tests/unit/test_events_transcript_logs.py` | 14 | Redaction, sink isolation, TP-U2-1, TP-U2-2, append-only files and permissions, log format, rotation |
| `tests/mcp/test_engine_and_client.py` | 29 | Every tool through real MCP messages, resolution rule, audit references, refusals, timeout, adapter refusals, TP-U2-3 |
| `tests/mcp/test_fleet_and_startup.py` | 32 | All 22 fixture devices score as designed (U2-NFR-1), MS-4 (notes never change a score), MS-6 (key absent from every written file, with a control), no library noise on the terminal, startup failures |
| `tests/architecture/test_rules_b2_b6_b8.py` | 19 | B2, B6, B8 with planted-violation controls |

## Results of the local run (2026-12-16, plan step 20)

| Gate | Result |
|---|---|
| `ruff check .`, `ruff format --check .` | Clean |
| `mypy` (18 source files) | No issues |
| `pytest --cov`, profile `ci`, Hypothesis database deleted first, run twice | 293 passed both times; 99% line and branch coverage overall; U2 modules 94% to 100% (target 90%) |
| `pip-audit --skip-editable` | No known vulnerabilities found |
| gitleaks over the working tree | No leaks found (after the change below) |
| Startup time (settings, policy, engine, first list) | 0.27 s (target under 3 s) |
| Scoring one device through the in-memory engine | about 1 ms each, 4.9 ms for the first (target under 200 ms) |

## Problems found during generation and fixed inside the approved design

- **Non-UTF-8 policy file crashed startup.** A test fed a binary policy
  file; `UnicodeDecodeError` escaped as a raw traceback. C5 requires a stated
  reason, so `load_configuration` now reports "policy file problem: not
  UTF-8 text".
- **A U1 generator control was flaky.** In the full suite the control that
  proves the biased generator reaches every good status failed once, because
  "certified pending verification" was rare and Hypothesis replayed saved
  examples between runs. The control now runs with no example database, a
  fixed seed and 5,000 tries, and generated report ages favor fresh data.
  Verified by deleting the database and running the suite twice.
- **Test keys looked like real keys.** gitleaks flagged three planted values
  in tests. They are now built at runtime from plain words, so CI's secret
  scan stays meaningful without an allowlist.

## Review before the code gate (plan step 21)

Codex was still at its usage limit. An independent fresh-context reviewer
reported 13 findings; the user chose Request Changes for all 13 (audit.md,
2026-12-16). Design text was updated first (business-rules.md S2, C1, C2,
C5, D3, D6, E6 and new rules L1 to L3), then only the affected code and
tests were regenerated.

| Finding | Fix | Test |
|---|---|---|
| Settings stopped at the first kind of problem (S2) | Field errors and cross-checks collected into one error | Three problems reported together |
| Refused engine calls not audited (D6) | Every tool records before looking up the device | Refused calls appear in the audit list; planted bug makes it fail |
| Lax evidence types (C2) | Strict models validated as JSON | Epoch number, "yes", "600" refused; non-JSON input refused |
| Malformed lists raised raw errors or became empty (C1) | `_items` raises `EvidenceShapeError`; startup catches it (C5) | Three malformed shapes; startup stops with a reason |
| Sink failure only on stderr (E6) | Logged at ERROR; stderr only when the log sink fails | Both paths |
| Rotated logs created 0644 (L1) | `PrivateRotatingFileHandler` opens every file 0600 | After a rollover; an existing 0644 file is tightened |
| chmod on user-named directories (L2) | `files.ensure_private_dir` sets 0700 only on directories it creates | An existing 0755 directory stays 0755 |
| Logging setup errors crashed startup (C5) | `build` raises `StartupError` for LOG_DIR and TRANSCRIPT_DIR | A file in place of each directory |
| Handlers dropped without closing (L3) | Old handlers closed when replaced | First handler's stream is closed |
| Text cut to 100 characters by the client; length checked before trimming (D3) | Client sends text whole; engine trims, then refuses over 100 | Long text refused; padded text still matches |
| TP-U2-2 flaky | Secrets that are part of "[redacted]" excluded from the generator | Suite run twice with a clean database |
| B8 check fooled by a comment; missed deletes | Rebuilt on the syntax tree: open modes, os.open flags, write_text, unlink, remove, rename, rmtree | Comment trick and six delete or rewrite snippets caught |
| TP-U2-3 checked one field | Every timestamp of every device compared | Property over all 22 devices |

## Results after the changes (2026-12-16)

| Gate | Result |
|---|---|
| `ruff check .`, `ruff format --check .`, `mypy` (19 files) | Clean |
| `pytest --cov`, profile `ci`, Hypothesis database deleted, run twice | 323 passed both times; 99% coverage |
| Control: D6 fix reverted in one tool | The new D6 test fails; restored, it passes |
| `pip-audit --skip-editable` | No known vulnerabilities found |
| gitleaks over the working tree | No leaks found |
