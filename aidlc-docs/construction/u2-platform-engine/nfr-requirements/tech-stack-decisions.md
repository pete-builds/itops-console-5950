# Tech Stack Decisions: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Requirements (U2)
Versions read from PyPI on 2026-12-16.

## New runtime dependencies

| Package | Range | Latest seen | Why |
|---|---|---|---|
| fastmcp | `>=4,<5` | 4.2.10 | MCP server (demo engine) and client (read client); the engine's major version |
| python-dotenv | `>=1,<2` | 1.2.4 | `dotenv_values` reads `.env` without exporting it (Q1 of functional design) |

## New development dependency

| Package | Range | Latest seen | Why |
|---|---|---|---|
| pytest-asyncio | `>=1,<2` | 1.5.0 | Async tests, `auto` mode |

## Evidence for the fastmcp choice (throwaway check, 2026-12-16)

A script outside the repository, run with Python 3.12 and fastmcp 4.2.10,
built a one-tool server and called it through `Client(server)`:

- `list_tools()` returned the tool name.
- A successful call returned the tool's dictionary as `structured_content`.
- A tool raising `ToolError("no device with that ID")` came back with
  `is_error: True` and the text unchanged, when called with
  `raise_on_error=False`.
- fastmcp printed its own "Error calling tool" log line to the terminal
  (hence NFR Q7).

## Considered and not chosen

| Option | Why not |
|---|---|
| The `mcp` SDK directly | More boilerplate for server and client; fastmcp is the engine's library, so the contract tests match what the real engine uses |
| Subprocess or HTTP transport for the demo engine | A second process, a port and tokens, for no gain in a local demo (functional design Q3) |
| pydantic-settings | Another dependency for what one validated model and `dotenv_values` already do |
| structlog | The standard `logging` module with a JSON formatter meets SEC-REQ-10 |
