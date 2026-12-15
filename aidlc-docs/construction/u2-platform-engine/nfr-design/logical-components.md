# Logical Components: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Design (U2)

| Component | Location | Responsibility | NFRs |
|---|---|---|---|
| Settings | `itops_console/settings.py` | `Settings`, `SettingsError`, `load_settings`, `secret_values` | S1 to S5 |
| Events | `itops_console/events.py` | `EventKind`, `Severity`, `SessionEvent`, `EventSink`, `EventBus` (redaction, sink isolation) | E1, E2, E6 |
| Transcript | `itops_console/transcript.py` | `TranscriptRecord`, `to_line`, `from_line`, `TranscriptWriter` | E3, E4, U2-NFR-6 |
| Logging | `itops_console/logs.py` | `configure_logging` (JSON, rotation, quiet libraries), `RedactingFilter`, `LogSink` | E5, U2-NFR-9 |
| Read client | `itops_console/mcp/clients.py` | `ReadClient` over a fastmcp transport; typed results; timeout; error translation | C1, Q1 |
| Evidence adapter | `itops_console/mcp/evidence.py` | `EngineEvidence`, `EvidenceShapeError`, `to_device_evidence` | C2, C3 |
| Scoring service | `itops_console/scoring.py` | `ScoringService.score_device` | C4 |
| Composition root | `itops_console/main.py` | `startup()` and `build()`; U3 adds the terminal and agent wiring and the console script | C5, B6 |
| Demo engine | `demo_engine/server.py`, `demo_engine/fleet.py` | fastmcp server with 12 read tools; 22 fixture devices with ages; audit list | D1 to D7 |
| `.env.example` | repository root | Every variable, no values | US-5.6 |
| Test support | `tests/support/fakes.py` | Fixed clock, recording sink, a fleet fixture | Testability |

## Text alternative for the wiring

`main.py` builds the settings, the policy, the demo engine, the read client
connected to it, the event bus with the transcript and log sinks, and the
scoring service. The scoring service uses the read client, the evidence
adapter and U1's `score_device`. The demo engine is a separate top-level
package; inside `itops_console`, only `mcp/clients.py` imports fastmcp (B2).

## Interfaces offered to U3

| Consumer | Uses |
|---|---|
| U3 identity resolver | `ReadClient.list_devices`, `resolve_device` |
| U3 tool registry | `ReadClient.call_tool` for the seven investigation tools and the catalog |
| U3 chat session | `ScoringService.score_device`, `EventBus.emit` |
| U3 terminal printer | An `EventSink` added to the bus in `main.py` |
