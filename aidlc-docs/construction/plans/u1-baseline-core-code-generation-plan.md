# Code Generation Plan: U1 Baseline core

**Stage**: CONSTRUCTION: Code Generation (U1)
**Created**: 2026-12-15
**This plan is the single source of truth for U1 code generation.**

## Unit context

- **Workspace root**: `/Users/ps959/code/itops-console` (greenfield; layout
  from `tech-env.md`, Units Generation Q5 = A: package `itops_console/`,
  tests grouped by kind, never `aidlc-docs/`)
- **Design inputs (approved 2026-12-15)**: `u1-baseline-core/functional-design/`
  (domain entities, business rules R0 to R7, C1 to C9, P1 to P6, properties
  TP-1 to TP-9), `nfr-requirements/` (U1-NFR-1 to 11, tech stack),
  `nfr-design/` (patterns, logical components)
- **Stories**: US-1.3, US-1.4, US-1.5, US-1.6, US-1.7, US-1.8, US-1.9,
  US-1.10, US-5.4; misuse MS-5
- **Depends on**: nothing. **Used by**: U2 (`parse_policy`, `score_device`,
  evidence types), U3 (`DeviceReport` as facts)
- **Data owned**: none persisted; the policy file is read-only input
- **Stakeholder gate**: cleared by the user 2026-12-15 (audit.md)
- **Review before the code gate**: Codex reviews the generated code and
  reports findings only (README, "Review on a solo project"); accepted
  findings come back as change requests through this workflow

## Steps

### Project structure setup
- [x] Step 1. `pyproject.toml`: project `itops-console`, Python `>=3.12,<3.13`,
  runtime deps pydantic and pyyaml, dev group from `tech-stack-decisions.md`,
  hatchling build, ruff, mypy (strict on `itops_console/baseline`), pytest and
  coverage configuration (branch coverage; `fail_under = 85`)
- [x] Step 2. `.python-version` (`3.12`); extend `.gitignore` for Python, uv,
  coverage, `.env`, `logs/`, `transcripts/`
- [x] Step 3. Package skeleton: `itops_console/__init__.py`,
  `itops_console/baseline/__init__.py`, `tests/__init__.py` files as needed

### Business logic generation
- [x] Step 4. `itops_console/baseline/models.py`: every enum and frozen
  dataclass in `domain-entities.md` (C1)
- [x] Step 5. `itops_console/baseline/policy.py`: boundary model with limits,
  `parse_policy`, `dump_policy`, `PolicyError` (C2; P1 to P6)
- [x] Step 6. `itops_console/baseline/rules.py`: `is_fresh`, release parsing,
  the seven `evaluate_*` functions (R1 to R7), `apply_unreliable_source`
  (R0.4), `RULES` table (C3)
- [x] Step 7. `itops_console/baseline/certification.py`:
  `resolve_device_class`, `device_status`, `is_stopped_reporting`,
  `score_device` (C4; C1 to C9)
- [x] Step 8. `policy/baseline.example.yaml`: the example policy with the
  values in `business-rules.md` and both unreliable sources (US-5.4)

### Business logic unit testing
- [x] Step 9. `tests/conftest.py` (Hypothesis profiles `ci` and `dev`) and
  `tests/support/strategies.py` (domain generators, TST-PBT-4)
- [x] Step 10. `tests/unit/test_rules_*.py`: example tests for R0 to R7 with
  every boundary in `business-rules.md` (US-1.5 to US-1.9, U1-NFR-1)
- [x] Step 11. `tests/unit/test_certification.py`: scope, class order,
  statuses, stopped reporting, per-class tests (US-1.3, US-1.4, US-1.10,
  NFR-Q-2)
- [x] Step 12. `tests/unit/test_policy.py`: example policy loads; one refusal
  test per limit and the MS-5 table; round trip example (US-5.4, MS-5)
- [x] Step 13. `tests/unit/test_properties.py`: TP-1 to TP-9 with Hypothesis
- [x] Step 14. `tests/architecture/`: checker for B1 and B9, each with a
  control test on a planted violation

### Business logic summary
- [x] Step 15. `aidlc-docs/construction/u1-baseline-core/code/code-summary.md`:
  files, how they map to the design, test counts and results

### API, repository and frontend layers
Not applicable to U1 (pure library; no API, storage or UI).

### Deployment artifacts and documentation
- [x] Step 16. `uv.lock` generated with hashes (`uv lock`)
- [x] Step 17. `.github/workflows/ci.yml`: the gates from NFR Q6, Actions
  pinned to commit SHAs
- [x] Step 18. README: a "Development" section (install uv, `uv sync`,
  `uv run pytest`, `uv run ruff check`, `uv run mypy`)
- [x] Step 19. Run every gate locally and record the real results in the
  code summary
- [x] Step 20. Codex review of the U1 code (findings only, no edits); Codex unavailable (usage limit), independent fresh-context review instead, 10 findings fixed through the workflow;
  findings presented at the gate

## Story traceability

| Story | Steps |
|---|---|
| US-1.3 Only active devices are scored | 7, 11 |
| US-1.4 Device class decides what is scored | 6, 7, 11 |
| US-1.5 to US-1.9 Check results | 6, 10 |
| US-1.10 Overall device status | 7, 11 |
| US-5.4 Change a threshold without a release | 5, 8, 12 |
| MS-5 A tampered policy file | 5, 12 |

## Estimated scope
20 steps; about 1,000 lines of application code and 1,200 lines of tests.
