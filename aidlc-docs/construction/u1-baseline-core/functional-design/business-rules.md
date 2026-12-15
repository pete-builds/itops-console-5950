# Business Rules: U1 Baseline core

**Stage**: CONSTRUCTION: Functional Design (U1)
**Modules**: `baseline/rules.py` (C3), `baseline/certification.py` (C4),
`baseline/policy.py` (C2)
**Answers applied**: Q1 to Q13 (functional design plan)

## R0. Rules common to every check

| ID | Rule | Source |
|---|---|---|
| R0.1 | Evaluation order inside a check: applicability, then "no record", then freshness, then the check's own rule. The first one that decides wins | Q1 |
| R0.2 | Freshness is inclusive: age `<=` window is fresh; window plus any amount is stale. Age is `now - reported_at` | FR-RULE-0c |
| R0.3 | A check listed in `skip_for_non_certified` is `not_applicable` for any class not in `certified_classes` | FR-CLS-4 |
| R0.4 | After the rule decides, a `fail` from a source listed in `unreliable_sources` for the device's OS (and release, when `min_release` is set) becomes `unverified`, reason prefixed exactly "source known to be unreliable: ", `source_reliable = False`, and the source's note added as the detail "unreliable source". Only `fail` changes. Sources are checked in order; one that does not apply (other check, other OS, release below `min_release`, or a release that cannot be compared) is skipped and the next one is checked (change 2026-12-15, review finding B, C) | FR-RULE-0d, Q4 |
| R0.5 | Advisories and details never change an outcome | FR-RULE-0e |
| R0.6 | Every result has a reason in plain words and a machine-readable `cause` | Q9 |

Release comparison for R0.4 (Q4): `YYH1`/`YYH2` parses to (year, half).
The source is unreliable when the device's release is greater than or equal
to `min_release`. If either value does not parse, that source is treated as
reliable, the detail "release not comparable: <value>" is added, and the
remaining sources are still checked (review finding B).

## R1. Encryption (FR-RULE-1)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record | `no_data` | `no_record` |
| 2 | record lists no `os` or `fixed_data` volume (removable ignored) | `no_data` | `no_fixed_volumes` (Q5) |
| 3 | older than `freshness` | `stale` | `stale_report` |
| 4 | any fixed volume not encrypted, or protection off | `fail` (reason names each volume) | `unencrypted_volume` / `protection_suspended` |
| 5 | otherwise | `pass` | `ok` |

## R2. Screen lock (FR-RULE-2, FR-RULE-3)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | class not certified (R0.3) | `not_applicable` | `class_not_scored` |
| 2 | no record | `no_data` | `no_record` |
| 3 | older than `freshness` | `stale` | `stale_report` |
| 4 | not enabled | `fail` | `disabled` |
| 5 | macOS and `macos_enabled_only` | `pass`; advisory `screen_lock_macos_timeout` if timeout reported above `macos_advisory_timeout_secs` | `ok` |
| 6 | Windows, no timeout reported | `no_data` | `no_timeout` |
| 7 | Windows, timeout 0 or above `max_timeout_secs` | `fail` | `timeout_out_of_range` |
| 8 | Windows, otherwise | `pass`; advisory `screen_lock_local_limit` if above `local_max_timeout_secs` | `ok` |

Boundaries tested: 0, 1, 900, 901, 1800, 1801 seconds; day 30 and day 31.
macOS results then pass through R0.4 (the policy lists macOS screen lock as
unreliable), so a macOS `fail` (disabled) is shown as `unverified`.

## R3. Patch enrollment (FR-RULE-4)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record, or `enrolled` false | `fail` "not enrolled in the central patch tool" | `no_record` / `not_enrolled` |
| 2 | enrolled, no check-in time | `stale` | `no_checkin` |
| 3 | last check-in older than `checkin_window` | `stale` | `stale_report` |
| 4 | otherwise | `pass` | `ok` |

## R4. OS patching (FR-RULE-5)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record | `no_data` | `no_record` |
| 2 | older than `freshness` (zero days still listed as details, Q2) | `stale` | `stale_report` |
| 3 | `vendor_supported` is `None` | `no_data` | `support_unknown` (Q3) |
| 4 | `vendor_supported` false and `unsupported_os_fails` | `fail` | `unsupported_os` |
| 5 | any unpatched vulnerability with `kev` or `cvss >= zero_day_cvss` | `fail`, no grace | `zero_day` |
| 6 | any missing `security` patch published more than `security_patch_grace` ago (strictly more: day 30 still in grace, day 31 fails) | `fail` | `overdue_security_patch` |
| 7 | otherwise | `pass` (missing patches still in grace listed as details) | `ok` |

Windows 11 25H2 and later then pass through R0.4.

## R5. Third-party patching (FR-RULE-6)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record | `no_data` | `no_record` |
| 2 | `inspected_at` older than the OS's inspection window (Windows 7 days, macOS 30 days) | `stale` | `stale_report` |
| 3 | any finding with a vulnerability that is `kev` or `cvss >= zero_day_cvss` | `fail`, any age | `zero_day` |
| 4 | any `critical` or `high` patch published more than `grace` (14 days) ago | `fail` | `overdue_patch` |
| 5 | otherwise | `pass` | `ok` |

When step 2 decides `stale`, every finding with a zero-day vulnerability is
still listed as the detail "zero-day in stale report" (Q2 applies to
FR-RULE-6 as well as FR-RULE-5; change 2026-12-15, review finding A).

Medium and low findings, and critical or high still in grace, are always
listed as details (Q6).

## R6. Endpoint protection (FR-RULE-7)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record, or `installed` false | `no_data` "agent missing or broken" | `agent_missing` (Q8) |
| 2 | installed, no check-in, or check-in older than `checkin_window` | `stale` | `stale_checkin` |
| 3 | otherwise | `pass` | `ok` |

## R7. Backup (FR-RULE-8)

| Step | Condition | Outcome | cause |
|---|---|---|---|
| 1 | no record | `no_data` | `no_record` |
| 2 | `last_connected` missing, or older than `connected_window` | `fail` | `not_connected` |
| 3 | otherwise | `pass` | `ok` |

Always (Q7): one detail per destination with its last completed time or
"never". Advisory `backup_last_completed` when the most recent completion
across destinations is older than `completed_advisory_window`, or when none
ever completed.

## C. Scope, class and device status (C4)

| ID | Rule | Source |
|---|---|---|
| C1 | `tdx_status` not `active`: status `clean_up`, no checks scored | FR-SCOPE-1, FR-SCOPE-2, Q10 |
| C2 | Class resolves in order: policy override for the device ID, then K2, then TDX; the first non-empty wins and its source is recorded | FR-CLS-1, FR-CLS-2 |
| C3 | No class from any source: status `cannot_score_class_unknown`, no checks scored | FR-CLS-3 |
| C4 | Blocking outcomes: `fail`, `no_data`, `stale` | FR-CERT-1 |
| C5 | Certified class, no blocking outcome, no `unverified`: `certified` | FR-CERT-3 |
| C6 | Certified class, no blocking outcome, at least one `unverified`: `certified_pending_verification` | FR-CERT-2 |
| C7 | Certified class, any blocking outcome: `not_certified` | FR-CERT-1 |
| C8 | Non-certified class: `hygiene_met` when no blocking outcome (`unverified` allowed, Q11), else `hygiene_not_met`. Never "certified" | FR-CERT-3, Q11 |
| C9 | `stopped_reporting` is true when every applicable result (not `not_applicable`) is `stale` or `no_data`, counting a patch-enrollment `fail` with cause `no_record` as silent (Q9). It is a flag beside the status, not a status | FR-CERT-4, Q9 |

## P. Policy file validation (C2, MS-5)

| ID | Rule | Source |
|---|---|---|
| P1 | Loaded with `yaml.safe_load` only; anything else that YAML can construct is refused. Nesting too deep for the parser is refused as "policy file nests too deeply" (change 2026-12-15, review finding D) | SEC-REQ-9 |
| P2 | File at most 64 KiB; unknown keys refused; `version` must be 1 | Q12 |
| P3 | Day windows 1 to 365; timeouts 1 to 86,400; CVSS thresholds 0.0 to 10.0; strings at most 200 characters; at most 5,000 overrides; device IDs match `^[A-Za-z0-9._-]{1,64}$`. Types are strict: a number must be a YAML number and a flag a YAML boolean; `true` is not a number and `"30"` or `"no"` are not accepted (change 2026-12-15, review finding F) | Q12 |
| P4 | `local_max_timeout_secs`, when set, is not above `max_timeout_secs` | consistency |
| P5 | Every problem raises `PolicyError` whose `reason` names the key path and the problem, never the file's raw content. A key in the path is shown as written only when it is at most 64 printable characters; otherwise it is shown as `<key>`. The reason is at most 1,000 characters (change 2026-12-15, review finding E) | FR-POL-1 |
| P6 | `dump_policy` then `parse_policy` returns an equal `Policy` | Q13, TST-PBT-3 |
