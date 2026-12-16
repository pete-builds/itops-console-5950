# Build and Test Summary: itops-console

**Stage**: CONSTRUCTION: Build and Test
**Run**: 2026-12-16T00:05Z (2026-12-15 19:05 America/New_York), work laptop
(macOS, Apple silicon), commit `7c4919b`
**Toolchain**: uv 0.11.8, Python 3.12.13
**CI on the same commit**: `ci` workflow passed (checks and secrets jobs)

Every number below is from a real run of the commands in the instruction
files. Nothing is estimated.

## Build status

| Item | Result |
|---|---|
| `uv sync --locked` | Success: 102 packages resolved, 99 checked, lock matches |
| `uv build` | Success in 0.85 s: `dist/itops_console-0.1.0-py3-none-any.whl`, `dist/itops_console-0.1.0.tar.gz` |
| `uv run itops-console </dev/null` | Exit 0: banner with "Demo engine: 20 invented devices" (the 20 active of 22 fixtures, rule D2), "Model: none (scoring-only mode: no LLM_API_KEY)", then "Goodbye." |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 58 files already formatted |
| `mypy` | Success: no issues found in 29 source files |

## Unit tests

| Item | Result |
|---|---|
| Total | 452 |
| Passed | 452 (`ci` profile, Hypothesis database deleted first; then again with the `dev` profile) |
| Failed | 0 |
| Coverage | 97.98% overall (floor 85%, enforced); lowest module `main.py` at 90% |
| Wall time | 26.7 s with coverage |
| Status | Pass |

## Integration tests

| Scenario | Command result | Status |
|---|---|---|
| 1. U2 engine and client to U1 scoring, whole fleet | 22 passed | Pass |
| 2. U3 terminal to U2 and U1, scoring-only session | 4 passed | Pass |
| 3. U3 agent loop through the registry to the engine | 1 passed | Pass |
| 4. Prompt injection across units (MS-4) | 2 passed (`test_chat.py::test_ms4_*`, `test_fleet_and_startup.py::test_ms4_*`) | Pass |
| 5. Live gateway smoke test (risk S-2) | **Not run: no gateway key.** `smoke_live.py` exited 2 with "no LLM_API_KEY configured; nothing to test" | Not run |
| 6. Fresh-machine README test (US-5.1) | Run after the gate, 2026-12-16T00:25Z, on cypher (second Mac, never set up for this project, uv 0.10.4), README steps only, empty uv cache: clone, `uv sync --locked`, session, tests in 21 s total; 452 passed. Rerun with no Python on the machine: uv downloaded CPython 3.12.12 itself, 452 passed, 20 s. One README defect: the sample session showed "Selected ..." before the baseline results; fixed to match the real output | Pass (well under the 15 min target, NFR-Q-8) |

Risk S-2 (tool calling through the gateway) stays open until scenario 5 runs.
Every agent test uses a scripted model, so no test has yet shown that the
real gateway model calls the tools correctly.

## Performance tests

Three runs of the script in `performance-test-instructions.md`; the table
shows the slowest run.

| Target | Source | Measured | Status |
|---|---|---|---|
| `score_device` under 5 ms per device | U1-NFR-5 | 0.011 ms (4,400 calls) | Pass |
| Startup under 3 s | U2-NFR-7 | 0.090 s | Pass |
| One device through the in-memory engine under 200 ms | U2-NFR-7 | 1.04 ms | Pass |
| Console overhead per tool call under 50 ms | U3-NFR-9 | 1.21 ms | Pass |
| Live question answered within 60 s | U3-NFR-9 | Not measured: needs the gateway key (scenario 5) | Not run |

Load and stress tests do not apply: one technician, one local console.

## Security tests

| Check | Result | Status |
|---|---|---|
| `pip-audit --skip-editable` | No known vulnerabilities found (exit 0) | Pass |
| `gitleaks git .` (full history) | No leaks found, 1.33 MB scanned | Pass |
| `gitleaks dir .` (working tree) | No leaks found, 2.22 MB scanned | Pass |
| Control: planted fake AWS key ID and secret in a throwaway repository | "leaks found: 2", exit 1, so the scan can fail | Pass |
| Misuse stories (MS-4, MS-5, MS-6) | 22 passed | Pass |
| Architecture rules with planted-violation controls | 116 passed | Pass |

Contract tests: N/A (one process, no services). End-to-end: scenarios 2 to
4 drive the terminal through every unit; the real-model run is scenario 5.

## Changes to the instruction files in this stage

- `performance-test-instructions.md`: the script did not measure the first
  target (pure `score_device`); it now does.
- `security-test-instructions.md`: the control expected exactly one leak;
  planting a key ID and a secret gives two. The expected result is now "at
  least 1, exit code 1".

## Overall status

| Item | Status |
|---|---|
| Build | Success |
| Automated tests | Pass (452 of 452; every scenario that can run offline passes) |
| Open items | Scenario 5 and the 60 s target (need `LLM_BASE_URL` and `LLM_API_KEY` in `.env`) |
| Ready for Operations | Yes for everything offline. The live gateway check (risk S-2) is still open and is also needed for the demo video |
