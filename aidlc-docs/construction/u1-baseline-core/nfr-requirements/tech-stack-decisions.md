# Tech Stack Decisions: U1 Baseline core

**Stage**: CONSTRUCTION: NFR Requirements (U1)
Versions read from PyPI on 2026-12-15. `pyproject.toml` caps each major
version (`>=X,<X+1`, or `<1` for 0.x tools); `uv.lock` pins exact versions
with hashes.

## Runtime (used by U1)

| Package | Range | Latest seen | Why |
|---|---|---|---|
| Python | `>=3.12,<3.13` | 3.12 via uv | `tech-env.md`; matches the engine (Q1) |
| pydantic | `>=2.7,<3` | 2.14.4 | Policy file boundary model with limits (SECURITY-05) |
| pyyaml | `>=6,<7` | 6.0.5 | `yaml.safe_load` for the policy file |

## Development (introduced by U1, used by every unit)

| Package | Range | Latest seen | Why |
|---|---|---|---|
| pytest | `>=9,<10` | 9.2.0 | Test runner (`tech-env.md`) |
| pytest-cov | `>=7,<8` | 7.1.0 | Branch coverage, CI floor |
| hypothesis | `>=6,<7` | 6.175.0 | Property-based tests (TST-PBT-1, DEV-8) |
| ruff | `>=0.17,<0.18` | 0.17.7 | Lint and format |
| mypy | `>=2,<3` | 2.4.1 | Type checks, strict on `baseline/` |
| types-PyYAML | `>=6,<7` | 6.0.12.20261215 | Types for pyyaml under mypy |
| pip-audit | `>=2,<3` | 2.10.1 | Vulnerability scan of the lock (SECURITY-10) |

`pytest-asyncio` arrives with U2, which has the first async code.

## Build, layout and CI

- **Build backend**: hatchling (pure Python, no build step for our code).
  Package `itops_console`; console script `itops-console` added in U2.
- **CI**: GitHub Actions on `ubuntu-latest`; `astral-sh/setup-uv`,
  `actions/checkout` and the gitleaks action pinned to commit SHAs (looked
  up when the workflow is written in Code Generation).
- **Tooling config** lives in `pyproject.toml` (`[tool.ruff]`,
  `[tool.mypy]`, `[tool.pytest.ini_options]`, `[tool.coverage]`).

## Considered and not chosen

| Option | Why not |
|---|---|
| attrs or plain classes for entities | Frozen dataclasses are standard library and need no dependency; pydantic is kept at the file boundary only |
| pydantic models for every internal type | Slower and heavier than frozen dataclasses for a pure engine; validation belongs at the edge (policy file, engine evidence) |
| tox or nox | `uv run` covers the commands; one fewer tool for a solo project |
| Python 3.14 (installed on this laptop) | `tech-env.md` and the engine use 3.12; uv installs 3.12 on demand |
