# NFR Design Patterns: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Design (U1)
**Answers applied**: Q1 to Q4 (NFR design plan)

| Pattern | Applied as | Meets |
|---|---|---|
| Functional core | Every function in `baseline/` takes evidence, policy and `now` as arguments and returns a value. The clock is read once, by U2, and passed in | U1-NFR-4, FR-RULE-0a |
| Parse at the edge (Q2) | `parse_policy` is the only place policy input is checked: size, `safe_load`, pydantic boundary model with `extra="forbid"` and limits, then conversion to frozen dataclasses | U1-NFR-6, U1-NFR-7, SECURITY-05 |
| Immutable values | All entities are `@dataclass(frozen=True)` with tuples and frozensets, so a rule cannot change evidence or another result | TP-8 determinism |
| Rule table (Q3) | `RULES: Mapping[CheckName, RuleFn]`, in display order; `score_device` iterates it, so a report has exactly seven results by construction | TP-1, R0.1 |
| Post-rule relabeling | `apply_unreliable_source` runs after each rule and only changes `fail` to `unverified`; rules stay unaware of source reliability | R0.4, TP-6 |
| Fail-closed policy load | Any policy problem raises `PolicyError(reason)` and startup stops; there is no default policy | FR-POL-1 |
| No caching (Q1) | Reports are recomputed per request; a cache could outlive a freshness window | R0.2 |
| Architecture tests with controls (Q4) | `tests/architecture/` parses source with `ast`: B1 (allowed imports for `baseline/`; no `open`, `datetime.now`, `time.time` or socket use) and B9 (no `pickle`, `shelve`, `requests`, LangChain family, `yaml.load`). Each rule has a control test that runs the checker on a planted bad snippet and expects a failure | U1-NFR-4, U1-NFR-7 |
| Deterministic property tests | Shared Hypothesis strategies in `tests/support/strategies.py`; profiles `ci` (derandomized, 200 examples) and `dev` (100) registered in `tests/conftest.py` | U1-NFR-3, U1-NFR-10, PBT-07, PBT-08 |

## Patterns considered and not used

| Pattern | Why not |
|---|---|
| Retry, circuit breaker, bulkhead | No external calls in U1 |
| Result caching | Q1 |
| Plugin discovery for checks | Seven fixed checks; dynamic loading would make B1 harder to enforce |

## Security Baseline compliance (this stage)

| Rule | Status | Note |
|---|---|---|
| SECURITY-05 | Compliant | Parse at the edge with limits |
| SECURITY-10 | Compliant (planned) | Locked, capped dependencies; pip-audit |
| SECURITY-13 | Compliant | `safe_load` only; B9 test with control |
| Others | N/A | As in `nfr-requirements.md` |

No blocking findings.
