# Code Summary: U1 Baseline core

**Stage**: CONSTRUCTION: Code Generation (U1)
**Plan**: `aidlc-docs/construction/plans/u1-baseline-core-code-generation-plan.md`
**Generated**: 2026-12-15

## Files created (application code at the workspace root)

| File | Design source | What it does |
|---|---|---|
| `pyproject.toml` | tech-stack-decisions.md | Python `>=3.12,<3.13`; pydantic, pyyaml; dev group; ruff (Python files only), mypy (strict on `baseline/`), pytest, coverage `fail_under = 85` |
| `.python-version`, `.gitignore` | NFR Q1 | Python 3.12; ignores `.env`, caches, `logs/`, `transcripts/` |
| `uv.lock` | U1-NFR-8 | 49 packages pinned with hashes; resolved with CPython 3.12.13 |
| `itops_console/baseline/models.py` | domain-entities.md | 9 enums and 31 frozen dataclasses: evidence per check, results, report, rule values, `Policy` |
| `itops_console/baseline/policy.py` | P1 to P6 | `parse_policy` (64 KiB cap, `yaml.safe_load`, boundary model with `extra="forbid"` and limits), `dump_policy`, `PolicyError` |
| `itops_console/baseline/rules.py` | R0 to R7 | `is_fresh` (inclusive), seven `evaluate_*` functions following each decision table, `apply_unreliable_source` with YYH1/YYH2 release parsing, the `RULES` table |
| `itops_console/baseline/certification.py` | C1 to C9 | `resolve_device_class`, `device_status`, `is_stopped_reporting` (Q9), `score_device` (UTC check, scope, class, rule table, status) |
| `policy/baseline.example.yaml` | business-rules.md | The example policy, both unreliable sources, one class override used by the demo fleet |
| `.github/workflows/ci.yml` | NFR Q6 | ruff, format, mypy, pytest with coverage (Hypothesis `ci` profile), pip-audit, gitleaks; Actions pinned to commit SHAs |
| `README.md` (section added) | plan step 18 | "Development": uv commands for every gate |

## Tests

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_rules_encryption_screen_lock.py` | 28 | R1, R2: every boundary (0, 1, 900, 901, 1800, 1801 s; day 30 and 31), advisories, macOS handling |
| `tests/unit/test_rules_patching.py` | 28 | R3, R4, R5: grace and window boundaries, CVSS 8.9 and 9.0, KEV, severities, zero day in stale data (Q2) |
| `tests/unit/test_rules_agent_backup_unreliable.py` | 26 | R6, R7, R0.2, R0.4: check-in windows, backup advisory and details, release parsing, relabeling |
| `tests/unit/test_certification.py` | 26 | C1 to C9: class order, clean-up, class unknown, per-class tests (NFR-Q-2), stopped reporting (Q9), UTC refusal |
| `tests/unit/test_policy.py` | 21 | Example policy, round trip, threshold change (US-5.4), every MS-5 refusal, no raw values in reasons |
| `tests/unit/test_properties.py` | 9 | TP-1 to TP-9 with Hypothesis (shared generators in `tests/support/strategies.py`) |
| `tests/architecture/test_rules_b1_b9.py` | 24 | B1 and B9 on the real package, each with planted-violation controls |
| **Total** | **162** | |

Shared support: `tests/conftest.py` (Hypothesis profiles `ci` and `dev`),
`tests/support/builders.py` (fixed clock, example policy, a healthy device),
`tests/support/strategies.py` (domain generators), `tests/architecture/checker.py`.

## Results of the local run (2026-12-15, plan step 19)

| Gate | Result |
|---|---|
| `uv sync --locked` | OK, Python 3.12.13 |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 21 files already formatted |
| `mypy` (strict on `baseline/`) | Success: no issues found in 6 source files |
| `pytest --cov` with `HYPOTHESIS_PROFILE=ci` | 162 passed; line and branch coverage 100% (543 statements, 116 branches) |
| Control: freshness made exclusive (`<=` to `<`) | 3 boundary tests failed, as they should; code restored |
| `pip-audit --skip-editable` | No known vulnerabilities found (exit 0) |
| `gitleaks git .` and `gitleaks dir .` | No leaks found; control repository with a planted key: leaks found 1 |

## Decisions made during generation (reflected here, design unchanged)

- `ruff` is limited to Python files (`include = ["*.py", "*.pyi"]`): its
  formatter otherwise rewrites Python examples inside Markdown, and it
  briefly changed `component-methods.md` and `docs/tech-env.md`; both were
  restored from git before anything was committed.
- `pip-audit` runs with `--skip-editable` because the project itself is not
  on PyPI.
- No license field in `pyproject.toml`: the repository has no license file.

## Review before the code gate (plan step 20)

Codex was not available: its account reached its usage limit (reset at
20:16 local time). An independent reviewer with a fresh context reviewed the
code against the design instead and reported 10 findings. The user chose
Request Changes for all 10 (audit.md, 2026-12-15).

| Finding | Design change | Code and test change |
|---|---|---|
| A. Zero-day hidden in a stale third-party report | R5: zero days listed as "zero-day in stale report" | `evaluate_third_party_patching`; regression test |
| B. One unparseable release skipped later sources | R0.4: skip that source, keep checking | `apply_unreliable_source`; regression test |
| C. Reason prefix differed from R0.4 | R0.4: exact prefix, note as a detail | `UNRELIABLE_PREFIX`; exact-string assertions |
| D. Deep nesting raised a raw RecursionError | P1: refused as "nests too deeply" | `parse_policy`; regression test |
| E. Reasons echoed long or non-printable keys | P5: such keys shown as `<key>`, reason capped at 1,000 characters | `_shown_key`, `_format_errors`; three tests |
| F. Lax types (`true` as days, `"30"`, `"no"`) | P3: strict types | Strict pydantic types; five refusal tests, one acceptance test |
| G. TP-2 and TP-4 never reached certified statuses | none | `scorable_devices()` generator; a control test that finds each good status |
| H. TP-6 ignored `min_release` | none | A property aimed at `apply_unreliable_source`; planted bug (release check removed) now fails it |
| I. `unsupported_os_fails: false` untested | none | Example test |
| J. Loose assertions, missing tests | none | Covered by the rows above |

## Results after the changes (2026-12-15)

| Gate | Result |
|---|---|
| `ruff check .`, `ruff format --check .` | Clean |
| `mypy` | No issues in 6 source files |
| `pytest --cov`, profile `ci` | 178 passed; 99.7% line and branch coverage (`rules.py` 100%; two lines in `policy.py` uncovered: the defensive RecursionError branch around validation, which the YAML parser reaches first) |
| Controls | Planted TP-2 bug (shared device certified): TP-2 fails. Planted TP-6 bug (release check removed): the new relabeling property fails. Earlier freshness control: 3 boundary tests fail |
| gitleaks | No leaks found |
