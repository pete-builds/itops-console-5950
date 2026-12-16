# Security Test Instructions: itops-console

**Stage**: CONSTRUCTION: Build and Test
**Extension**: Security Baseline (enabled, Q29 = A); OWASP Top 10 for LLM
Applications mapping in `docs/tech-env.md`

| Check | Command | Expected |
|---|---|---|
| Known-vulnerable dependencies (SECURITY-10) | `uv run pip-audit --skip-editable` | "No known vulnerabilities found" |
| Secrets in history (SECURITY-09) | `gitleaks git . --no-banner` | "no leaks found" |
| Secrets in the working tree | `gitleaks dir . --no-banner --max-target-megabytes 5` | "no leaks found" |
| Control for the secret scan | Plant a fake AWS key ID and secret in a throwaway repository, commit, and run `gitleaks git <dir>` | "leaks found: N" with N at least 1, exit code 1 |
| Misuse stories in the suite | `uv run pytest -k "ms4 or ms6 or Misuse or misuse"` | All pass |
| Architecture rules with controls | `uv run pytest tests/architecture` | All pass |

Misuse stories covered by automated tests after the scope change:

| Story | Tests |
|---|---|
| MS-4 Prompt injection through device data | `tests/mcp/test_fleet_and_startup.py::test_ms4_*`, `tests/agent/test_chat.py::test_ms4_*` |
| MS-5 A tampered policy file | `tests/unit/test_policy.py::TestMisuseTamperedPolicy`, `TestReviewFindingsPolicy` |
| MS-6 Fishing for secrets | `tests/mcp/test_fleet_and_startup.py::test_ms6_*`, `tests/agent/test_chat.py::test_ms6_*`, redaction property TP-U2-2 |

MS-1, MS-2 and MS-3 (web page and approval misuse) were dropped with U4 by
the 2026-12-15 scope change.
