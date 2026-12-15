# NFR Requirements: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Requirements (U1)
**Answers applied**: Q1 to Q7 (NFR requirements plan)

| ID | Category | Requirement | Measured by |
|---|---|---|---|
| U1-NFR-1 | Correctness | Every rule in `business-rules.md` has example tests pinning each boundary (0, 1, 900, 901, 1800, 1801 seconds; day N and N+1 for every window; CVSS 8.9 and 9.0; grace day N and N+1) | pytest |
| U1-NFR-2 | Correctness | 100% branch coverage of `baseline/rules.py`; at least 95% line coverage of `baseline/` | pytest-cov in CI |
| U1-NFR-3 | Correctness | Testable properties TP-1 to TP-9 hold under Hypothesis | pytest, profile `ci` |
| U1-NFR-4 | Determinism | No clock read, I/O or randomness in `baseline/` (FR-RULE-0a); same inputs give an equal report (TP-8) | Architecture test B1, TP-8 |
| U1-NFR-5 | Performance | `score_device` under 5 ms per device on the demo laptop | One measurement in Build and Test (Q2) |
| U1-NFR-6 | Security (SECURITY-05) | The policy file is the unit's only external input. Limits P2 to P4; refusal names the key path, never echoes raw content | Policy refusal tests, one per limit |
| U1-NFR-7 | Security (SECURITY-13) | YAML through `yaml.safe_load` only; no `pickle` or `shelve` anywhere | Architecture test B9; a test that a `!!python/object` tag is refused |
| U1-NFR-8 | Supply chain (SECURITY-10) | Dependencies capped by major version, locked with hashes in `uv.lock`, installed with `uv sync --locked`; `pip-audit` clean; Actions pinned to SHAs | CI |
| U1-NFR-9 | Maintainability | `mypy --strict` passes on `baseline/`; `ruff check` and `ruff format --check` pass; every public function has a one-line docstring | CI |
| U1-NFR-10 | Reproducibility (PBT-08) | CI runs Hypothesis derandomized; a failure prints a reproduction blob | CI profile `ci` |
| U1-NFR-11 | Portability | Python 3.12 exactly; runs on macOS and Windows laptops (pure Python, no native extension of our own) | uv-installed 3.12 in CI and locally |

## Not applicable to U1

| Category | Why |
|---|---|
| Scalability | Library code over about 20 fixture devices on one laptop |
| Availability and resilience | No running service; Resiliency Baseline disabled (Q30 = B) |
| Usability and accessibility | No interface in U1 |
| Authentication, logging, secrets | U1 holds no secrets and logs nothing; U2 owns logging |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-05 Input validation | Compliant (planned) | U1-NFR-6 |
| SECURITY-10 Supply chain | Compliant (planned) | U1-NFR-8; SBOM deferred by the 2026-12-15 scope change |
| SECURITY-13 Integrity | Compliant (planned) | U1-NFR-7 |
| SECURITY-01 to 04, 06 to 09, 11, 12, 14, 15 | N/A | No storage, network, web, auth, logging or external calls in U1 |

No blocking findings.
