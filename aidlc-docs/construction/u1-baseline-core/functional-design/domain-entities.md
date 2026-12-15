# Domain Entities: U1 Baseline core

**Stage**: CONSTRUCTION: Functional Design (U1)
**Module**: `itops_console/baseline/models.py` (C1)
**Answers applied**: Q3, Q4, Q6, Q7, Q9 (functional design plan)

All entities are frozen dataclasses or string enums. Datetimes are always
timezone-aware UTC; a naive datetime is a programming error and raises
`ValueError` where it enters (`DeviceEvidence` construction in U2's adapter,
and `score_device`'s `now`). Nothing here performs I/O.

## Enumerations

| Enum | Values (string value) |
|---|---|
| `Outcome` | `pass`, `fail`, `no_data`, `stale`, `not_applicable`, `unverified` |
| `CheckName` | `encryption`, `screen_lock`, `patch_enrollment`, `os_patching`, `third_party_patching`, `endpoint_protection`, `backup` (this order is the display order) |
| `DeviceClass` | `personal_productivity`, `shared`, `special_purpose` |
| `OsFamily` | `windows`, `macos` |
| `TdxStatus` | `active`, `inactive`, `absent` |
| `DeviceStatus` | `certified`, `certified_pending_verification`, `not_certified`, `hygiene_met`, `hygiene_not_met`, `cannot_score_class_unknown`, `clean_up` |
| `Severity` | `critical`, `high`, `medium`, `low` |
| `VolumeKind` | `os`, `fixed_data`, `removable` |

## Results

| Entity | Fields |
|---|---|
| `Advisory` | `code: str` (stable, for example `screen_lock_local_limit`), `message: str` |
| `Detail` | `label: str`, `value: str` (always-shown facts, for example "last completed: Office NAS, 2026-12-01") |
| `CheckResult` | `check: CheckName`, `outcome: Outcome`, `reason: str`, `cause: str` (machine-readable, Q9: for example `no_record`, `stale_report`, `timeout_out_of_range`, `zero_day`), `source_reliable: bool = True`, `advisories: tuple[Advisory, ...] = ()`, `details: tuple[Detail, ...] = ()` |
| `ClassResolution` | `device_class: DeviceClass \| None`, `source: Literal["override", "k2", "tdx", "none"]` |
| `DeviceReport` | `device_id: str`, `hostname: str`, `os: OsFamily`, `os_version: str`, `device_class: DeviceClass \| None`, `class_source: str`, `status: DeviceStatus`, `stopped_reporting: bool`, `results: tuple[CheckResult, ...]` (empty for `clean_up` and `cannot_score_class_unknown`), `scored_at: datetime` |

## Evidence (one type per check; `None` on `DeviceEvidence` means "no record")

| Entity | Fields |
|---|---|
| `Volume` | `name: str`, `kind: VolumeKind`, `encrypted: bool`, `protection_on: bool` |
| `EncryptionEvidence` | `volumes: tuple[Volume, ...]`, `reported_at: datetime` |
| `ScreenLockEvidence` | `enabled: bool`, `timeout_secs: int \| None`, `reported_at: datetime` |
| `PatchEnrollmentEvidence` | `enrolled: bool`, `last_checkin: datetime \| None` |
| `MissingPatch` | `patch_id: str`, `title: str`, `severity: Severity`, `published_at: datetime`, `security: bool` |
| `Vulnerability` | `cve: str`, `cvss: float` (0.0 to 10.0), `kev: bool` |
| `OsPatchEvidence` | `os_release: str` (for example `24H2`, `15.2`), `vendor_supported: bool \| None` (Q3), `missing: tuple[MissingPatch, ...]`, `vulnerabilities: tuple[Vulnerability, ...]` (unpatched OS vulnerabilities), `reported_at: datetime` |
| `ThirdPartyFinding` | `product: str`, `patch: MissingPatch`, `vulnerabilities: tuple[Vulnerability, ...]` |
| `ThirdPartyPatchEvidence` | `findings: tuple[ThirdPartyFinding, ...]`, `inspected_at: datetime` |
| `EndpointProtectionEvidence` | `installed: bool`, `last_checkin: datetime \| None` |
| `BackupDestination` | `name: str`, `last_completed: datetime \| None` |
| `BackupEvidence` | `last_connected: datetime \| None`, `destinations: tuple[BackupDestination, ...]` |
| `DeviceEvidence` | `device_id`, `hostname`, `os: OsFamily`, `os_version: str`, `k2_class: DeviceClass \| None`, `tdx_class: DeviceClass \| None`, `tdx_status: TdxStatus`, and one optional field per check: `encryption`, `screen_lock`, `patch_enrollment`, `os_patching`, `third_party_patching`, `endpoint_protection`, `backup` |
| `DeviceContext` | `device_id: str`, `os: OsFamily`, `os_version: str`, `device_class: DeviceClass` (built by `score_device` after class resolution; rules never see a device without a class) |

## Policy (rule values)

| Entity | Fields (policy file key in brackets) |
|---|---|
| `EncryptionRule` | `freshness: timedelta` [`freshness_days`] |
| `ScreenLockRule` | `freshness`, `max_timeout_secs: int` (official, 1800), `local_max_timeout_secs: int \| None` (advisory, 900), `macos_enabled_only: bool`, `macos_advisory_timeout_secs: int \| None` (advisory, 1800) |
| `PatchEnrollmentRule` | `checkin_window: timedelta` [`checkin_days`] |
| `OsPatchingRule` | `freshness`, `security_patch_grace: timedelta` [`grace_days`, 30], `zero_day_cvss: float` [9.0], `unsupported_os_fails: bool` |
| `ThirdPartyPatchingRule` | `windows_inspection_window`, `macos_inspection_window`, `grace: timedelta` [`grace_days`, 14], `failing_severities: frozenset[Severity]` [`critical`, `high`], `zero_day_cvss: float` [9.0] |
| `EndpointProtectionRule` | `checkin_window` [`checkin_days`, 14] |
| `BackupRule` | `connected_window` [`last_connected_days`, 30], `completed_advisory_window` [`last_completed_advisory_days`, 30] |
| `UnreliableSource` | `check: CheckName`, `os: OsFamily`, `min_release: str \| None` (`YYH1`/`YYH2` form, Q4), `note: str` |
| `Policy` | `version: int` (must be 1), `certified_classes: frozenset[DeviceClass]`, `skip_for_non_certified: frozenset[CheckName]`, the seven rules above, `unreliable_sources: tuple[UnreliableSource, ...]`, `class_overrides: Mapping[str, DeviceClass]` (device ID to class, FR-CLS-2) |

## Relationships

```
DeviceEvidence --(class resolution, Policy.class_overrides)--> ClassResolution
DeviceEvidence + Policy + now --(7 rules)--> 7 x CheckResult
CheckResult[] + DeviceClass + Policy --(certification)--> DeviceStatus
all of the above --> DeviceReport
```

Every arrow is a pure function in `baseline/`; the only inputs are the
evidence, the policy and `now`.
