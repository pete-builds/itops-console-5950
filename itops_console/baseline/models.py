"""Core types for the baseline: evidence, rules, results and reports (C1).

Every entity is immutable. Datetimes are timezone-aware UTC. Nothing here
performs I/O, reads the clock or calls a model (FR-RULE-0a).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal


class Outcome(StrEnum):
    """The six possible outcomes of one check (FR-RULE-0b)."""

    PASS = "pass"  # noqa: S105 (an outcome name, not a password)
    FAIL = "fail"
    NO_DATA = "no_data"
    STALE = "stale"
    NOT_APPLICABLE = "not_applicable"
    UNVERIFIED = "unverified"


class CheckName(StrEnum):
    """The seven baseline checks, in display order."""

    ENCRYPTION = "encryption"
    SCREEN_LOCK = "screen_lock"
    PATCH_ENROLLMENT = "patch_enrollment"
    OS_PATCHING = "os_patching"
    THIRD_PARTY_PATCHING = "third_party_patching"
    ENDPOINT_PROTECTION = "endpoint_protection"
    BACKUP = "backup"


class DeviceClass(StrEnum):
    """How a device is used, which decides certification (FR-CLS-4)."""

    PERSONAL_PRODUCTIVITY = "personal_productivity"
    SHARED = "shared"
    SPECIAL_PURPOSE = "special_purpose"


class OsFamily(StrEnum):
    """Operating system family."""

    WINDOWS = "windows"
    MACOS = "macos"


class TdxStatus(StrEnum):
    """Asset-record status; only active devices are in scope (FR-SCOPE-1)."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ABSENT = "absent"


class DeviceStatus(StrEnum):
    """One overall status per device (FR-CERT-1 to FR-CERT-3)."""

    CERTIFIED = "certified"
    CERTIFIED_PENDING_VERIFICATION = "certified_pending_verification"
    NOT_CERTIFIED = "not_certified"
    HYGIENE_MET = "hygiene_met"
    HYGIENE_NOT_MET = "hygiene_not_met"
    CANNOT_SCORE_CLASS_UNKNOWN = "cannot_score_class_unknown"
    CLEAN_UP = "clean_up"


class Severity(StrEnum):
    """Vendor severity of a missing patch."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class VolumeKind(StrEnum):
    """Kind of disk volume; removable volumes are never scored."""

    OS = "os"
    FIXED_DATA = "fixed_data"
    REMOVABLE = "removable"


# --- Results -----------------------------------------------------------------


@dataclass(frozen=True)
class Advisory:
    """A note shown beside a result that never changes its outcome (FR-RULE-0e)."""

    code: str
    message: str


@dataclass(frozen=True)
class Detail:
    """An always-shown fact, such as the last backup per destination."""

    label: str
    value: str


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check for one device, with its reason."""

    check: CheckName
    outcome: Outcome
    reason: str
    cause: str
    source_reliable: bool = True
    advisories: tuple[Advisory, ...] = ()
    details: tuple[Detail, ...] = ()


# --- Evidence (None on DeviceEvidence means "no record") ---------------------


@dataclass(frozen=True)
class Volume:
    """One disk volume in an encryption record."""

    name: str
    kind: VolumeKind
    encrypted: bool
    protection_on: bool


@dataclass(frozen=True)
class EncryptionEvidence:
    """FileVault or BitLocker state per volume."""

    volumes: tuple[Volume, ...]
    reported_at: datetime


@dataclass(frozen=True)
class ScreenLockEvidence:
    """Screen-lock state and timeout from inventory."""

    enabled: bool
    timeout_secs: int | None
    reported_at: datetime


@dataclass(frozen=True)
class PatchEnrollmentEvidence:
    """Record in the central patch tool."""

    enrolled: bool
    last_checkin: datetime | None


@dataclass(frozen=True)
class MissingPatch:
    """A patch that is available but not installed."""

    patch_id: str
    title: str
    severity: Severity
    published_at: datetime
    security: bool


@dataclass(frozen=True)
class Vulnerability:
    """An unpatched vulnerability reported by the scanner."""

    cve: str
    cvss: float
    kev: bool


@dataclass(frozen=True)
class OsPatchEvidence:
    """Operating-system patch state and vendor support."""

    os_release: str
    vendor_supported: bool | None
    missing: tuple[MissingPatch, ...]
    vulnerabilities: tuple[Vulnerability, ...]
    reported_at: datetime


@dataclass(frozen=True)
class ThirdPartyFinding:
    """One missing third-party application patch."""

    product: str
    patch: MissingPatch
    vulnerabilities: tuple[Vulnerability, ...] = ()


@dataclass(frozen=True)
class ThirdPartyPatchEvidence:
    """Third-party patch inspection results."""

    findings: tuple[ThirdPartyFinding, ...]
    inspected_at: datetime


@dataclass(frozen=True)
class EndpointProtectionEvidence:
    """Endpoint protection agent presence and check-in."""

    installed: bool
    last_checkin: datetime | None


@dataclass(frozen=True)
class BackupDestination:
    """One backup destination and its last completed backup."""

    name: str
    last_completed: datetime | None


@dataclass(frozen=True)
class BackupEvidence:
    """Backup client connection and per-destination completions."""

    last_connected: datetime | None
    destinations: tuple[BackupDestination, ...]


@dataclass(frozen=True)
class DeviceEvidence:
    """Everything known about one device, normalized from the engine."""

    device_id: str
    hostname: str
    os: OsFamily
    os_version: str
    k2_class: DeviceClass | None
    tdx_class: DeviceClass | None
    tdx_status: TdxStatus
    encryption: EncryptionEvidence | None = None
    screen_lock: ScreenLockEvidence | None = None
    patch_enrollment: PatchEnrollmentEvidence | None = None
    os_patching: OsPatchEvidence | None = None
    third_party_patching: ThirdPartyPatchEvidence | None = None
    endpoint_protection: EndpointProtectionEvidence | None = None
    backup: BackupEvidence | None = None


@dataclass(frozen=True)
class DeviceContext:
    """The facts every rule needs about the device being scored."""

    device_id: str
    os: OsFamily
    os_version: str
    device_class: DeviceClass


@dataclass(frozen=True)
class ClassResolution:
    """The resolved device class and where it came from (FR-CLS-1)."""

    device_class: DeviceClass | None
    source: Literal["override", "k2", "tdx", "none"]


@dataclass(frozen=True)
class DeviceReport:
    """The complete scored result for one device."""

    device_id: str
    hostname: str
    os: OsFamily
    os_version: str
    device_class: DeviceClass | None
    class_source: str
    status: DeviceStatus
    stopped_reporting: bool
    results: tuple[CheckResult, ...]
    scored_at: datetime


# --- Policy (rule values) ----------------------------------------------------


@dataclass(frozen=True)
class EncryptionRule:
    """Encryption freshness window."""

    freshness: timedelta


@dataclass(frozen=True)
class ScreenLockRule:
    """Screen-lock limits: official, local advisory, and macOS handling."""

    freshness: timedelta
    max_timeout_secs: int
    local_max_timeout_secs: int | None
    macos_enabled_only: bool
    macos_advisory_timeout_secs: int | None


@dataclass(frozen=True)
class PatchEnrollmentRule:
    """Patch-tool check-in window."""

    checkin_window: timedelta


@dataclass(frozen=True)
class OsPatchingRule:
    """OS patch freshness, grace period and zero-day threshold."""

    freshness: timedelta
    security_patch_grace: timedelta
    zero_day_cvss: float
    unsupported_os_fails: bool


@dataclass(frozen=True)
class ThirdPartyPatchingRule:
    """Third-party inspection windows, grace period and severities."""

    windows_inspection_window: timedelta
    macos_inspection_window: timedelta
    grace: timedelta
    failing_severities: frozenset[Severity]
    zero_day_cvss: float


@dataclass(frozen=True)
class EndpointProtectionRule:
    """Endpoint protection check-in window."""

    checkin_window: timedelta


@dataclass(frozen=True)
class BackupRule:
    """Backup connection window and last-completed advisory window."""

    connected_window: timedelta
    completed_advisory_window: timedelta


@dataclass(frozen=True)
class UnreliableSource:
    """A data source whose failures are shown as unverified (FR-RULE-0d)."""

    check: CheckName
    os: OsFamily
    min_release: str | None
    note: str


@dataclass(frozen=True)
class Policy:
    """The whole baseline policy, loaded from the policy file."""

    version: int
    certified_classes: frozenset[DeviceClass]
    skip_for_non_certified: frozenset[CheckName]
    encryption: EncryptionRule
    screen_lock: ScreenLockRule
    patch_enrollment: PatchEnrollmentRule
    os_patching: OsPatchingRule
    third_party_patching: ThirdPartyPatchingRule
    endpoint_protection: EndpointProtectionRule
    backup: BackupRule
    unreliable_sources: tuple[UnreliableSource, ...] = ()
    class_overrides: Mapping[str, DeviceClass] = field(default_factory=dict)
