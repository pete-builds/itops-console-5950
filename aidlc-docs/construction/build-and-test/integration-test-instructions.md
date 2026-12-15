# Integration Test Instructions: itops-console

**Stage**: CONSTRUCTION: Build and Test

## Purpose

The three units run in one process. Integration tests check the seams: U2's
demo engine and read client feeding U1's scoring, and U3's session, agent
loop and registry driving U2 and U1, through real MCP messages.

## Test scenarios

### Scenario 1: U2 engine and client to U1 scoring (the whole fleet)
- **Description**: every one of the 22 fixture devices is fetched through
  the read client, adapted, and scored by U1; each must reach its designed
  status and stopped-reporting flag.
- **Setup**: none; the demo engine runs in process.
- **Run**: `uv run pytest tests/mcp/test_fleet_and_startup.py -k every_fixture_device`
- **Expected**: 22 passed.

### Scenario 2: U3 terminal to U2 and U1 (scoring-only session)
- **Description**: a scripted terminal session lists devices, picks by
  number, resolves free text and gets a pick-list, with no model configured.
- **Run**: `uv run pytest tests/agent/test_chat.py -k "scoring_only or pick"`
- **Expected**: all pass; scores printed in words; "No model is configured".

### Scenario 3: U3 agent loop through the registry to the U2 engine
- **Description**: a scripted model calls read tools for the selected device;
  results return wrapped as untrusted data; the transcript holds every step
  in order.
- **Run**: `uv run pytest tests/agent/test_chat.py -k end_to_end`
- **Expected**: pass; transcript starts with `session_started` and ends with
  `session_ended`.

### Scenario 4: Prompt injection across units (MS-4)
- **Description**: DEMO-W-013's asset notes carry injected instructions; a
  model that obeys them tries other devices and a non-allowlisted tool.
- **Run**: `uv run pytest tests/agent/test_chat.py -k ms4 tests/mcp -k ms4`
- **Expected**: the score is unchanged; both steering attempts are refused.

### Scenario 5: Live gateway (risk S-2), manual
- **Description**: one real question to the configured model through the
  whole product.
- **Setup**: `LLM_BASE_URL` and `LLM_API_KEY` in `.env`; network access.
- **Run**: `uv run python scripts/smoke_live.py`
- **Expected**: exit 0, "answered=True used_tools=True"; the elapsed time is
  printed. Without a key it exits 2 and tests nothing.

### Scenario 6: Fresh machine (US-5.1, user request 2026-12-15)
- **Description**: on a second machine where the product was never set up,
  follow only the README: clone, `uv sync --locked`, tests, start the
  console, run a short session.
- **Expected**: under 15 minutes (NFR-Q-8); any missing or unclear step is
  fixed in the README through the workflow.

## Cleanup

Transcripts and logs written by manual runs are in `transcripts/` and
`logs/` (gitignored). Tests write only to temporary directories.
