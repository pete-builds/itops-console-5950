# Functional Design Plan: U1 Baseline core

**Stage**: CONSTRUCTION: Functional Design (U1)
**Created**: 2026-12-15
**Inputs**: `unit-of-work.md` (U1), `unit-of-work-story-map.md` (US-1.3 to
US-1.10, US-5.4, MS-5), `requirements.md` sections 3.1 to 3.3 and 4.6,
`component-methods.md` C1 to C4, `docs/tech-env.md` (example rule and policy)
**Depth**: full (unit-of-work.md: most of the product's business logic)

**Answer mode** (audit.md, 2026-12-15): every `[Answer]:` below holds the
AI's recommended answer, marked "(recommended, approved at the gate)". The
user approves or changes them together with the artifacts at the stage gate.

## Plan steps

- [x] 1. Read the U1 definition, its stories and requirements
- [x] 2. Identify open business-logic questions (below)
- [x] 3. Record recommended answers for the user's review at the gate
- [x] 4. Generate `domain-entities.md` (exact fields of C1 types)
- [x] 5. Generate `business-rules.md` (each check's decision table, class,
      scope, certification, policy validation)
- [x] 6. Generate `business-logic-model.md` (the `score_device` flow and the
      testable properties, PBT-01)
- [x] 7. Validate: every U1 requirement traced; no I/O, clock or model in any
      rule (FR-RULE-0a)
- [x] 8. User approval at the gate (2026-12-15, "good job approved")

No frontend components: U1 has no user interface.

## Questions

### Q1. Order of evaluation inside one check
Several conditions can hold at once (for example a stale report that also
shows a failure). Which wins?

A) Applicability first, then "no record", then freshness, then the rule
   itself: not_applicable > no_data > stale > fail/pass
B) A failure always wins, even on stale data
C) Other

[Answer]: A (recommended, approved at the gate). Old data cannot prove a
current failure, and the technician's next step for stale data is
"reconnect", not "fix". The tech-env example rule already uses this order.

### Q2. A zero-day in a stale Tenable report
FR-RULE-5 and FR-RULE-6 fail immediately on a KEV or CVSS 9.0+ finding. If
the report holding that finding is itself stale, what is the outcome?

A) stale, with the zero-day listed as a detail so it is never hidden
B) fail, overriding freshness
C) Other

[Answer]: A (recommended, approved at the gate). Consistent with Q1; the
detail line keeps the finding visible, and the agent explains it.

### Q3. Where "vendor supported" comes from for OS patching
FR-RULE-5 fails an unsupported OS version.

A) The engine's evidence carries `vendor_supported: true | false`; the rule
   reads it
B) The policy file lists supported versions per OS
C) Other

[Answer]: A (recommended, approved at the gate). Support windows change
monthly and the engine already reads vendor data; keeping it out of the
policy keeps U1 pure and the policy short. A missing value means `no_data`.

### Q4. How "Windows 11 25H2 and later" is compared
The unreliable-source entry has `min_release: "25H2"`.

A) Parse releases of the form `YYH1` / `YYH2` into (year, half) and compare
   numerically; a release that does not parse is treated as reliable and
   logged as a detail
B) Compare the strings
C) Other

[Answer]: A (recommended, approved at the gate). String comparison breaks at
"100H1"-style values and hides mistakes; an unparseable release must not
silently turn a failure into "unverified".

### Q5. Encryption record with no fixed volumes
A record exists but lists no fixed internal volumes.

A) no_data, reason "encryption record lists no fixed volumes"
B) pass
C) Other

[Answer]: A (recommended, approved at the gate). A pass needs positive
evidence. Removable volumes are ignored in every case.

### Q6. Which third-party severities count
FR-RULE-6 fails on "critical or high" patches older than 14 days.

A) Severities are `critical`, `high`, `medium`, `low`. Critical and high
   older than 14 days fail; zero days fail at any age; medium and low are
   listed as details only
B) Count every missing patch
C) Other

[Answer]: A (recommended, approved at the gate).

### Q7. Backup with several destinations
FR-RULE-8 decides on "connected within 30 days" and adds an advisory on the
last completed backup.

A) `last_connected` is per device and decides the outcome. The advisory uses
   the most recent `last_completed` across destinations: flagged when it is
   older than 30 days or when no destination ever completed. Every
   destination's last completed time is shown as a detail
B) Every destination must have completed within 30 days
C) Other

[Answer]: A (recommended, approved at the gate).

### Q8. Endpoint protection record that says "not installed"
FR-RULE-7: no record is `no_data`, "agent missing or broken".

A) A record with `installed: false` is also `no_data` with the same reason
B) `installed: false` is `fail`
C) Other

[Answer]: A (recommended, approved at the gate). Both cases have the same
cause and the same fix (reinstall the agent), and the requirement names
the outcome for "missing".

### Q9. Patch enrollment's "no record = fail" and "stopped reporting"
FR-CERT-4 flags a device whose every applicable check is `stale` or
`no_data`. But a silent device has no patch-tool record, which FR-RULE-4
scores as `fail`, so it could never be flagged.

A) For the stopped-reporting test only, a patch-enrollment `fail` whose
   cause is "no record" counts as silent. The check's own outcome stays
   `fail`
B) Leave it: a device with no patch record is never "stopped reporting"
C) Other

[Answer]: A (recommended, approved at the gate). Without this the flag can
never fire on the devices it exists for. The result carries a machine-
readable `cause` ("no_record") so the test does not parse reason text.

### Q10. Scope and class, in which order
A device can be inactive in TDX and also have no class.

A) Scope first: not active in TDX means status `clean_up` and no check is
   scored; then class: no class means `cannot_score_class_unknown` and no
   check is scored
B) Class first
C) Other

[Answer]: A (recommended, approved at the gate). FR-SCOPE-2 says inactive
devices are "not scored"; the clean-up list is what the technician acts on.

### Q11. "unverified" on a non-certified (shared or special-purpose) device
FR-CERT-2 defines "certified pending verification" for personal
productivity devices only.

A) For non-certified classes, `unverified` does not block "baseline hygiene:
   met"; the unverified results stay visible with their label
B) `unverified` blocks hygiene
C) Other

[Answer]: A (recommended, approved at the gate). Mirrors FR-CERT-2: a
failure from a source known to be unreliable is not evidence of a problem.

### Q12. Limits for the policy file (SECURITY-05, MS-5)
A) File at most 64 KiB; strings at most 200 characters; day windows 1 to
   365; timeouts 1 to 86,400 seconds; at most 5,000 per-device overrides;
   device IDs 1 to 64 characters of letters, digits, dot, dash and
   underscore; unknown keys refused (`extra="forbid"`)
B) No limits beyond types
C) Other

[Answer]: A (recommended, approved at the gate).

### Q13. Policy round trip (TST-PBT-3)
A) `dump_policy` writes the validated model with `yaml.safe_dump` in a fixed
   key order; `parse_policy(dump_policy(p)) == p` for every valid policy
B) No dump function
C) Other

[Answer]: A (recommended, approved at the gate).
