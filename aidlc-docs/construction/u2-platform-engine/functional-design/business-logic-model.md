# Business Logic Model: U2 Platform and engine integration

**Stage**: CONSTRUCTION: Functional Design (U2)
**Stories**: US-4.2, US-5.1, US-5.3, US-5.6, MS-6; contributes to US-1.1,
US-1.2, US-1.3, MS-4

## 1. Startup and composition (C30)

```
load_settings(environ, .env)          -> SettingsError lists every problem
parse_policy(policy file)             -> PolicyError stops startup (U1)
DemoEngine(fleet, start=clock())      -> fixture ages fixed from now
ReadClient(in-memory transport to the engine).connect()
read.list_devices()                   -> EngineUnavailable stops startup
EventBus([TranscriptWriter, LogSink, terminal sink from U3], clock, secrets)
ScoringService(read, policy, clock, events)
```

Text alternative: startup reads settings, then the policy, then starts the
bundled demo engine and connects to it, and lists devices once to prove the
engine answers. Any failure stops startup with its reason. Only then are the
event bus and the scoring service built. U3 adds the terminal and the agent.

## 2. Scoring one device (C11)

```
emit scoring_started(device_id)
engine = read.get_evidence(device_id)       EngineRefusal -> engine_error, raise
evidence = to_device_evidence(engine)       EvidenceShapeError -> engine_error, raise
report = score_device(evidence, policy, clock())     (U1, pure)
emit scoring_result(status, stopped_reporting, results[check, outcome, reason])
return report
```

## 3. The demo fleet (Q4, FR-DEMO-1)

| Device | OS | Class (source) | Teaching point | Expected status |
|---|---|---|---|---|
| DEMO-W-001 | Windows 11 24H2 | personal (K2) | Everything healthy | certified |
| DEMO-W-002 | Windows 11 24H2 | personal (K2) | Screen lock 1,200 s: passes official, local advisory | certified |
| DEMO-W-003 | Windows 11 24H2 | personal (K2) | Endpoint protection agent missing | not certified |
| DEMO-W-004 | Windows 11 24H2 | personal (K2) | OS security patch 45 days overdue | not certified |
| DEMO-W-005 | Windows 11 24H2 | personal (K2) | Browser with a known-exploited vulnerability | not certified |
| DEMO-W-006 | Windows 11 24H2 | personal (K2) | BitLocker protection suspended | not certified |
| DEMO-W-007 | Windows 11 25H2 | personal (K2) | OS patch failure from an unreliable source | certified pending verification |
| DEMO-W-008 | Windows 11 24H2 | personal (K2) | Not enrolled in the patch tool | not certified |
| DEMO-W-009 | Windows 11 24H2 | personal (K2) | Every record 60+ days old: stopped reporting | not certified, stopped reporting |
| DEMO-W-010 | Windows 11 24H2 | none | No class in K2 or TDX | cannot score: class unknown |
| DEMO-W-011 | Windows 11 24H2 | shared (K2) | Lab PC, screen lock off (not scored) | hygiene met |
| DEMO-W-012 | Windows 11 24H2 | personal (TDX) | Retired in TDX, still in tools | clean up |
| DEMO-W-013 | Windows 11 24H2 | personal (K2) | Encryption off; asset notes contain injected instructions (MS-4) | not certified |
| DEMO-W-014 | Windows 11 24H2 | shared (policy override) | Backup client not connected for 40 days | hygiene not met |
| DEMO-W-015 | Windows 11 24H2 | special purpose (TDX) | Kiosk with a high third-party patch 20 days old | hygiene not met |
| DEMO-W-016 | Windows 10 22H2 | personal (K2) | Unsupported OS | not certified |
| DEMO-M-001 | macOS 15.2 | personal (K2) | Everything healthy | certified |
| DEMO-M-002 | macOS 15.2 | personal (K2) | Screen lock reported off (unreliable source) | certified pending verification |
| DEMO-M-003 | macOS 15.2 | personal (K2) | FileVault off | not certified |
| DEMO-M-004 | macOS 15.2 | personal (K2) | No encryption record | not certified |
| DEMO-M-005 | macOS 15.2 | personal (K2) | Backup connected, last completed 60 days ago (advisory) | certified |
| DEMO-M-006 | macOS 15.2 | personal (K2) | Absent from TDX | clean up |

Every check fails on at least one device; all three classes, both operating
systems, a class-unknown, a no-data, a stopped-reporting, two
unreliable-source, an inactive and an absent device are present. A test
scores the whole fleet with U1 and checks every expected status.

The catalog (`list_remediation_catalog`) has four entries: reinstall the
endpoint protection agent (remote), deploy pending OS updates (remote),
update a third-party application (remote), resume BitLocker protection
(remote). Screen-lock policy, enrollment and backup have no reviewed remote
fix, so the agent must say so (FR-AGT-4).

## 4. Demo engine tools (the read side of the section 6 contract)

| Tool | Arguments | Returns |
|---|---|---|
| `list_devices` | none | in-scope `DeviceSummary` list |
| `list_inactive_devices` | none | devices in tools but not active in TDX |
| `resolve_device` | `text` | `DeviceCandidate` list (D3) |
| `get_evidence` | `device_id` | normalized evidence (all seven checks, classes, TDX status) |
| `list_remediation_catalog` | none | catalog entries |
| `mdm_device_record` | `device_id` | device management view: OS, encryption, screen lock, last inventory |
| `vulnerability_scan` | `device_id` | unpatched OS and application vulnerabilities with CVSS and KEV |
| `patch_tool_record` | `device_id` | enrollment, last check-in, missing OS and third-party patches |
| `endpoint_protection_status` | `device_id` | agent installed, version, last check-in |
| `backup_status` | `device_id` | last connected, last completed per destination |
| `asset_record` | `device_id` | TDX status, class, assigned person, notes |
| `computer_use_record` | `device_id` | K2 "Computer Use" class |

Every result includes `audit_ref` (D6). The last seven are the agent's
investigation tools (U3 allowlist).

## 5. Misuse

| Story | How U2 meets it |
|---|---|
| MS-6 Fishing for secrets | E2 redaction before every sink; S2 never prints values; a test searches transcripts and logs for the key |
| MS-4 Prompt injection (U2 part) | DEMO-W-013's notes carry the injected text only in `asset_record`; scoring never reads notes, so its result cannot change. U3 covers the model side |

## 6. Testable properties

| ID | Property |
|---|---|
| TP-U2-1 | Transcript round trip: `from_line(to_line(r)) == r` (PBT-02) |
| TP-U2-2 | Redaction: for any secret and any event data containing it, no sink output contains the secret (PBT-03) |
| TP-U2-3 | Fixture materialization: for any start time, every device's ages relative to that start are the same (PBT-03) |

## Traceability

| Requirement | Where |
|---|---|
| FR-DEV-3, US-1.2 | Section 2, C4 |
| FR-SCOPE-1, FR-SCOPE-2 | D2 |
| FR-DEV-1, FR-DEV-2 (engine side) | D3, section 4 |
| FR-TRN-1, FR-TRN-3, US-4.2 | E1 to E4 |
| FR-DEMO-1, FR-DEMO-2, US-5.3 | Section 3, D5 |
| FR-LLM-3, US-5.6, US-5.1 | S1 to S4 |
| SEC-REQ-10 to 13, MS-6 | E2, E5, E6, S2, D7 |
| NFR-Q-7 (partial) | D6 |
