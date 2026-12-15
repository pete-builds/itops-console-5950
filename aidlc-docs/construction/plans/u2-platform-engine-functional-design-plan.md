# Functional Design Plan: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Functional Design (U2)
**Created**: 2026-12-15 (drafted while the U1 code review ran, at the user's
instruction; finalized after the U1 code gate was approved 2026-12-16)
**Inputs**: `unit-of-work.md` (U2, and "Workflow change: Construction scope"),
`requirements.md` 3.4, 3.8, 3.9, 3.10, 4.5, section 6 (engine contract),
`component-methods.md` C6, C8, C11, C26 to C30, stories US-4.2, US-5.1,
US-5.3, US-5.6, MS-6, U1 interfaces (`parse_policy`, `score_device`,
evidence types)
**Depth**: standard (the approval store and act guard, which needed full
depth, were dropped by the scope change)

**Answer mode**: recommended answers, approved at the gate (audit.md,
2026-12-15).

## Plan steps

- [x] 1. Read U2's slimmed definition and its stories
- [x] 2. Identify open questions, including open items 3 and 9 from
      `unit-of-work.md` (open items 5 and 8 are gone with the act server)
- [x] 3. Record recommended answers
- [x] 4. Generate `domain-entities.md`
- [x] 5. Generate `business-rules.md`
- [x] 6. Generate `business-logic-model.md`, including the demo engine and
      its fixture fleet
- [x] 7. Validate traceability
- [x] 8. User approval at the gate (2026-12-16, "continue")

## Questions

### Q1. Loading `.env` (open item 3)
A) `python-dotenv`'s `dotenv_values` reads the file into a dictionary
   without touching the process environment; real environment variables
   win over the file
B) A small hand-written parser
C) Other

[Answer]: A (recommended, approved at the gate). A hand-written parser
would have to handle quoting and comments correctly; a small, widely used
library is safer. It adds one runtime dependency.

### Q2. Missing gateway key
A) The console starts in "scoring only" mode: device lists, scoring and
   evidence work; asking the agent prints that no model is configured. A
   present but invalid setting (for example an `http://` gateway URL) still
   stops startup with the reason
B) Refuse to start without a key
C) Other

[Answer]: A (recommended, approved at the gate). FR-LLM-3 already says
scoring works without the model; this lets a reader without a key still run
and see the product, and the README says how to get one.

### Q3. Demo engine transport
A) The demo engine is a fastmcp server object in the same process; the read
   client talks to it over fastmcp's in-memory transport (real MCP messages,
   no network, no second terminal, no tokens)
B) A subprocess over stdio
C) HTTP on loopback with tokens

[Answer]: A (recommended, approved at the gate). Follows the scope change;
the client still speaks MCP, so pointing it at the real engine later is a
transport change, not a redesign.

### Q4. Fixture fleet composition (FR-DEMO-1, US-5.3)
A) 22 devices, each built for one teaching point, listed in
   `business-logic-model.md` section 3: every check failing somewhere, both
   operating systems, all three classes, a class-unknown device, a no-data
   device, a stopped-reporting device, two unreliable-source devices, an
   inactive and an absent device, an advisory-only device, and a
   prompt-injection device for MS-4
B) A random fleet
C) Other

[Answer]: A (recommended, approved at the gate).

### Q5. Fixture time (FR-DEMO-2)
A) Fixtures are written as "days ago" numbers and turned into timestamps
   from the real clock when the demo engine starts, so every run shows the
   same ages; the console scores with the real current time
B) Fixed dates
C) Other

[Answer]: A (recommended, approved at the gate).

### Q6. Free-text device resolution in the demo engine (FR-DEV-2)
A) Text is trimmed and limited to 100 characters. Case-insensitive exact
   match on device ID, hostname or serial number; case-insensitive
   substring match on the assigned person's name. All matches are returned
   with what they matched on; the console never picks among several
B) Fuzzy matching
C) Other

[Answer]: A (recommended, approved at the gate). Exact matches on
identifiers avoid a wrong device; a name search needs substrings.

### Q7. Evidence the console cannot read
A) If the engine's evidence for a device fails validation, that device is
   not scored at all: the console reports "the engine returned evidence the
   console cannot read" and records an engine error. No partial score
B) Score the parts that validate
C) Other

[Answer]: A (recommended, approved at the gate). A partial score could show
"certified" for a device whose failing check was the unreadable part.

### Q8. Audit references (NFR-Q-7, partial)
A) Every demo-engine tool result carries `audit_ref` (`demo-000001`
   upward) and the engine keeps an in-memory audit list of each call; the
   transcript records the reference with each tool result, and a test
   checks the two match
B) No audit references in the demo
C) Other

[Answer]: A (recommended, approved at the gate).

### Q9. Transcript files (FR-TRN-1, FR-TRN-3)
A) One JSON Lines file per session at `transcripts/<session_id>.jsonl`,
   session ID 16 random hex characters, opened in append mode only; the
   directory is created owner-only (0700). Each line: `seq`, `at`,
   `session_id`, `kind`, `severity`, `data`
B) One shared file
C) Other

[Answer]: A (recommended, approved at the gate).

### Q10. Local logs (SEC-REQ-10, SEC-REQ-11)
A) JSON lines to `logs/itops-console.log`, rotated at midnight, 90 files
   kept; secret values replaced by `[redacted]` before formatting
B) Plain text logs
C) Other

[Answer]: A (recommended, approved at the gate).

### Q11. Engine unavailable at startup (open item 9)
A) Startup connects to the engine and lists devices once; failure stops
   startup with "cannot reach the engine" and the reason. Errors later in a
   session are reported per request and the session continues
B) Start anyway
C) Other

[Answer]: A (recommended, approved at the gate).
