# NFR Requirements Plan: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Requirements (U1)
**Created**: 2026-12-15
**Inputs**: U1 functional design (approved 2026-12-15), `requirements.md`
4.1, 4.4, 4.5, 4.6, `docs/tech-env.md`, `component-dependency.md` (rules
B1, B9), current package versions read from PyPI on 2026-12-15
**Depth**: light (execution plan), since `tech-env.md` already fixes most of
the stack

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved functional design
- [x] 2. Assess each NFR category for a pure, in-memory rule engine
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-requirements.md`
- [x] 5. Generate `tech-stack-decisions.md`
- [x] 6. User approval at the gate (2026-12-15, "approved, continue to NFR design")

Categories assessed and found not applicable to U1: scalability (one laptop,
about 20 devices, no service), availability (no running service; U1 is a
library), usability (no interface). Recorded as N/A in `nfr-requirements.md`.

## Questions

### Q1. Python version
`tech-env.md` says 3.12 "to match the engine's container". This laptop has
3.14; uv can install 3.12.

A) Exactly 3.12 (`requires-python = ">=3.12,<3.13"`), installed by uv
B) 3.12 or later
C) Other

[Answer]: A (recommended, approved at the gate). The README then needs only
`uv sync`, and uv fetches 3.12 on a fresh laptop (NFR-Q-8).

### Q2. Performance target for scoring
A) `score_device` under 5 ms per device on the demo laptop, measured once in
   Build and Test; no timing assertion in CI (timing tests are flaky on
   shared runners)
B) A CI timing test
C) No target

[Answer]: A (recommended, approved at the gate).

### Q3. Coverage targets for U1
A) 100% branch coverage of `baseline/rules.py` (NFR-Q-1); at least 95% line
   coverage of `baseline/`; the CI floor for the whole package is 85%
   (NFR-Q-9)
B) 85% everywhere
C) Other

[Answer]: A (recommended, approved at the gate).

### Q4. Type checking
A) `mypy --strict` on `itops_console/baseline/`; standard mypy with
   `disallow_untyped_defs` on the rest of the package
B) Strict everywhere
C) Other

[Answer]: A (recommended, approved at the gate). This is what
`unit-of-work.md` says; strict elsewhere would cost time on third-party
types (fastmcp, openai) for little safety gain.

### Q5. Hypothesis profiles (PBT-08)
A) Profile `ci`: `derandomize=True`, 200 examples, no deadline; profile
   `dev`: 100 examples. Selected by `HYPOTHESIS_PROFILE`; CI sets `ci`.
   Failures print the reproduction blob
B) Defaults
C) Other

[Answer]: A (recommended, approved at the gate).

### Q6. CI gates after the scope change
A) On every push and pull request: `uv sync --locked`, `ruff check`,
   `ruff format --check`, `mypy`, `pytest` with the coverage floor,
   `pip-audit`, gitleaks over full history. Every Action pinned to a commit
   SHA. SBOM and forbidden-terms check deferred (scope change)
B) Tests only
C) Other

[Answer]: A (recommended, approved at the gate).

### Q7. Architecture rules enforced from U1
A) B1 (`baseline/` imports only the standard library, pydantic, pyyaml and
   itself; no `open`, clock or network) and B9 (no `pickle`, `shelve`,
   `requests`, prohibited frameworks, or `yaml.load`), as tests that read
   the source with `ast`
B) Rely on review
C) Other

[Answer]: A (recommended, approved at the gate).
