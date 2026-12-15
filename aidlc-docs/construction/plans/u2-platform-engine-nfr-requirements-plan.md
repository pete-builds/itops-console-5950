# NFR Requirements Plan: U2 Platform and engine integration

**Stage**: CONSTRUCTION: NFR Requirements (U2)
**Created**: 2026-12-16
**Inputs**: U2 functional design (approved 2026-12-16), U1 NFR decisions,
`requirements.md` 4.3 to 4.6, package versions read from PyPI 2026-12-16,
and a throwaway check of the fastmcp 4 in-memory client (outside the
repository; see `tech-stack-decisions.md`)
**Depth**: light

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read the approved functional design
- [x] 2. Verify the open fastmcp risk from `tech-env.md` with a throwaway
      script (in-memory client, structured results, tool errors)
- [x] 3. Record questions with recommended answers
- [x] 4. Generate `nfr-requirements.md` and `tech-stack-decisions.md`
- [x] 5. User approval at the gate (2026-12-16, "continue")

## Questions

### Q1. MCP library and version
A) fastmcp `>=4,<5` (4.2.10 today, the engine's major) for both the demo
   engine server and the read client
B) The lower-level `mcp` SDK directly
C) Other

[Answer]: A (recommended, approved at the gate). The throwaway check showed
the in-memory client returns structured results and tool errors verbatim.
Cost: fastmcp pulls about 60 packages; pip-audit covers them.

### Q2. Async tests
A) pytest-asyncio `>=1,<2` in `auto` mode
B) anyio's pytest plugin
C) Other

[Answer]: A (recommended, approved at the gate). Named in `tech-env.md`.

### Q3. Performance targets
A) Startup (settings, policy, engine, first device list) under 3 seconds;
   scoring one device through the in-memory engine under 200 ms; both
   measured once in Build and Test, not timed in CI
B) Timed CI tests
C) Other

[Answer]: A (recommended, approved at the gate).

### Q4. File permissions for records
A) `transcripts/` and `logs/` created owner-only (0700); files created
   0600; both directories gitignored
B) Default permissions
C) Other

[Answer]: A (recommended, approved at the gate). Transcripts hold the whole
conversation; another local user should not read them (SEC-REQ-13).

### Q5. Coverage for U2
A) At least 90% line coverage of U2's modules; the package floor stays 85%
B) Same as U1 (100% branch)
C) Other

[Answer]: A (recommended, approved at the gate). U2 is mostly wiring and
I/O; U1 holds the logic that needs full branch coverage.

### Q6. Architecture rules from U2
A) Add B2 (only `mcp/clients.py` imports fastmcp inside `itops_console`;
   the demo engine lives in its own top-level package `demo_engine/`), B6
   (only `main.py` constructs shared components) and B8 (only
   `transcript.py` opens transcript files, append mode only), each with a
   control
B) Rely on review
C) Other

[Answer]: A (recommended, approved at the gate).

### Q7. Third-party log noise
A) fastmcp's own loggers are set to WARNING-and-above into the JSON log
   file and never print to the terminal; the console reports engine errors
   itself, once, in plain words
B) Leave library logging as is
C) Other

[Answer]: A (recommended, approved at the gate). The throwaway check showed
fastmcp prints its own "Error calling tool" line, which would duplicate and
clutter the technician's terminal.
