# Unit Test Execution: itops-console

**Stage**: CONSTRUCTION: Build and Test

## Run the unit tests

### 1. Execute all tests

```bash
HYPOTHESIS_PROFILE=ci uv run pytest --cov --cov-report=term
```

The `ci` Hypothesis profile is derandomized (same examples every run, 200
per property); the default `dev` profile uses 100 random examples. No test
calls a model or the network.

### 2. What the suite contains

| Folder | Unit | What it proves |
|---|---|---|
| `tests/unit/test_rules_*.py` | U1 | Every rule boundary in `business-rules.md` R0 to R7 |
| `tests/unit/test_certification.py` | U1 | Scope, class order, statuses, stopped reporting |
| `tests/unit/test_policy.py` | U1 | Policy limits and the tampered-file misuse cases (MS-5) |
| `tests/unit/test_properties.py` | U1 | Properties TP-1 to TP-9 |
| `tests/unit/test_settings.py`, `test_events_transcript_logs.py` | U2 | Settings, redaction, transcripts, logs, permissions |
| `tests/mcp/` | U2 | Demo engine tools over real MCP messages, adapter, client, whole fleet, startup |
| `tests/agent/` | U3 | Model client, registry, prompts, loop, terminal, full runs with a scripted model |
| `tests/architecture/` | All | Rules B1, B2, B4, B6, B7, B8, B9, each with a planted-violation control |

### 3. Review the results

- **Expected**: every test passes, 0 failures.
- **Coverage**: at least 85% overall (enforced by `fail_under`); 100% branch
  coverage of `baseline/rules.py`; at least 90% of U2 and U3 modules.
- **Report**: printed in the terminal (`--cov-report=term`); add
  `--cov-report=html` for `htmlcov/`.

### 4. If a test fails

Fix it through the workflow, not by editing code directly: describe the
failure to the agent, update the design document that owns the rule, then
regenerate the affected code (see the project README and AI-DLC "Never vibe
code").

### 5. Lint, types and supply chain

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pip-audit --skip-editable
```

CI (`.github/workflows/ci.yml`) runs all of these on every push, plus
gitleaks over the full history.
