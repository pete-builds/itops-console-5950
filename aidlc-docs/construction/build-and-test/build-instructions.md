# Build Instructions: itops-console

**Stage**: CONSTRUCTION: Build and Test
**Units built**: U1 Baseline core, U2 Platform and engine integration (with
the bundled demo engine), U3 Agent and terminal chat. One Python package
(`itops_console`) plus `demo_engine`; there is no compile step.

## Prerequisites

| Item | Value |
|---|---|
| Build tool | uv 0.11 or later (installs Python 3.12 itself) |
| Python | 3.12 exactly (`.python-version`, `requires-python = ">=3.12,<3.13"`) |
| Dependencies | Locked with hashes in `uv.lock`: pydantic, pyyaml, fastmcp 4, python-dotenv, openai 3; dev group: pytest, pytest-asyncio, pytest-cov, hypothesis, ruff, mypy, types-PyYAML, pip-audit |
| Environment variables | None required to build. To use the agent: `LLM_BASE_URL`, `LLM_API_KEY` (see `.env.example`) |
| System | macOS, Linux or Windows laptop; about 300 MB for the environment; network access to PyPI for the first install and to the gateway for the agent |

## Build steps

### 1. Install dependencies

```bash
git clone https://github.com/pete-builds/itops-console-5950.git
cd itops-console-5950
uv sync --locked
```

`--locked` refuses to run if `uv.lock` does not match `pyproject.toml`, and
uv checks every package against its recorded hash.

### 2. Configure the environment (optional)

```bash
cp .env.example .env
# edit .env: LLM_BASE_URL and LLM_API_KEY for the agent; leave the key empty
# for scoring-only mode
```

### 3. Build all units

```bash
uv build            # optional: produces the wheel and sdist in dist/
```

The console runs from source with `uv run itops-console`; building a wheel
is not needed to use it.

### 4. Verify the build

```bash
uv run itops-console </dev/null      # starts, prints the banner, exits at end of input
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

- **Expected output**: the banner with "Demo engine: 20 invented devices"
  and the model line, then "Goodbye."; ruff "All checks passed!"; mypy
  "Success: no issues found".
- **Build artifacts**: `.venv/` (environment), `dist/` (only with `uv build`).
- **Acceptable warnings**: none expected.

## Troubleshooting

### `uv sync --locked` fails with "lockfile needs to be updated"
- **Cause**: `pyproject.toml` changed without refreshing the lock.
- **Solution**: run `uv lock`, review the diff, commit both files.

### uv cannot download Python 3.12
- **Cause**: no network, or a proxy blocks python-build-standalone.
- **Solution**: install Python 3.12 from python.org, then `uv sync --locked`
  again; uv uses it.

### "itops-console cannot start: settings problem ..."
- **Cause**: a bad value in `.env` or the environment; the message names each
  variable.
- **Solution**: fix the named variables (`.env.example` lists them all).
