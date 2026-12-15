"""Engine evidence at the boundary, converted to core evidence (C8; C2, C3).

The engine's normalized evidence is validated strictly (unknown fields and
enum values refused, timestamps must carry a UTC offset). If anything fails,
the device is not scored at all: no partial score (Q7).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from itops_console.baseline.models import (
    BackupDestination,
    BackupEvidence,
    DeviceClass,
    DeviceEvidence,
    EncryptionEvidence,
    EndpointProtectionEvidence,
    MissingPatch,
    OsFamily,
    OsPatchEvidence,
    PatchEnrollmentEvidence,
    ScreenLockEvidence,
    Severity,
    TdxStatus,
    ThirdPartyFinding,
    ThirdPartyPatchEvidence,
    Volume,
    VolumeKind,
    Vulnerability,
)

Text = Annotated[str, Field(min_length=1, max_length=200)]
Count = Annotated[int, Field(ge=0, le=86_400 * 7)]


class EvidenceShapeError(ValueError):
    """The engine returned evidence the console cannot read."""


class _M(BaseModel):
    # Strict (C2): validated as JSON, so timestamps must be ISO 8601 text with an
    # offset, booleans must be booleans and numbers must be numbers.
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class _Volume(_M):
    name: Text
    kind: VolumeKind
    encrypted: bool
    protection_on: bool


class _Encryption(_M):
    volumes: list[_Volume] = Field(max_length=32)
    reported_at: AwareDatetime


class _ScreenLock(_M):
    enabled: bool
    timeout_secs: Count | None
    reported_at: AwareDatetime


class _PatchEnrollment(_M):
    enrolled: bool
    last_checkin: AwareDatetime | None


class _Patch(_M):
    patch_id: Text
    title: Text
    severity: Severity
    published_at: AwareDatetime
    security: bool


class _Vuln(_M):
    cve: Text
    cvss: Annotated[float, Field(ge=0.0, le=10.0)]
    kev: bool


class _OsPatching(_M):
    os_release: Text
    vendor_supported: bool | None
    missing: list[_Patch] = Field(max_length=200)
    vulnerabilities: list[_Vuln] = Field(max_length=200)
    reported_at: AwareDatetime


class _Finding(_M):
    product: Text
    patch: _Patch
    vulnerabilities: list[_Vuln] = Field(default_factory=list, max_length=50)


class _ThirdParty(_M):
    findings: list[_Finding] = Field(max_length=200)
    inspected_at: AwareDatetime


class _EndpointProtection(_M):
    installed: bool
    last_checkin: AwareDatetime | None


class _Destination(_M):
    name: Text
    last_completed: AwareDatetime | None


class _Backup(_M):
    last_connected: AwareDatetime | None
    destinations: list[_Destination] = Field(max_length=20)


class EngineEvidence(_M):
    """Mirrors the engine's normalized evidence for one device."""

    device_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{1,64}$")]
    hostname: Text
    os: OsFamily
    os_version: Text
    k2_class: DeviceClass | None
    tdx_class: DeviceClass | None
    tdx_status: TdxStatus
    encryption: _Encryption | None = None
    screen_lock: _ScreenLock | None = None
    patch_enrollment: _PatchEnrollment | None = None
    os_patching: _OsPatching | None = None
    third_party_patching: _ThirdParty | None = None
    endpoint_protection: _EndpointProtection | None = None
    backup: _Backup | None = None


def _utc(ts: datetime) -> datetime:
    return ts.astimezone(UTC)


def _opt_utc(ts: datetime | None) -> datetime | None:
    return None if ts is None else _utc(ts)


def _patch(p: _Patch) -> MissingPatch:
    return MissingPatch(p.patch_id, p.title, p.severity, _utc(p.published_at), p.security)


def _vulns(vs: list[_Vuln]) -> tuple[Vulnerability, ...]:
    return tuple(Vulnerability(v.cve, v.cvss, v.kev) for v in vs)


def parse_engine_evidence(raw: object) -> EngineEvidence:
    """Validate raw engine JSON; raise EvidenceShapeError if it is not readable."""
    try:
        return EngineEvidence.model_validate_json(json.dumps(raw))
    except (TypeError, ValueError) as exc:
        if not isinstance(exc, ValidationError):
            raise EvidenceShapeError(
                "the engine returned evidence the console cannot read (not JSON)"
            ) from None
        fields = sorted({".".join(str(p) for p in e["loc"][:2]) for e in exc.errors()})
        raise EvidenceShapeError(
            "the engine returned evidence the console cannot read (fields: "
            + ", ".join(fields[:5])
            + ")"
        ) from None


def to_device_evidence(engine: EngineEvidence) -> DeviceEvidence:
    """Convert engine evidence to core evidence, every timestamp in UTC."""
    e = engine
    return DeviceEvidence(
        device_id=e.device_id,
        hostname=e.hostname,
        os=e.os,
        os_version=e.os_version,
        k2_class=e.k2_class,
        tdx_class=e.tdx_class,
        tdx_status=e.tdx_status,
        encryption=None
        if e.encryption is None
        else EncryptionEvidence(
            tuple(
                Volume(v.name, v.kind, v.encrypted, v.protection_on) for v in e.encryption.volumes
            ),
            _utc(e.encryption.reported_at),
        ),
        screen_lock=None
        if e.screen_lock is None
        else ScreenLockEvidence(
            e.screen_lock.enabled, e.screen_lock.timeout_secs, _utc(e.screen_lock.reported_at)
        ),
        patch_enrollment=None
        if e.patch_enrollment is None
        else PatchEnrollmentEvidence(
            e.patch_enrollment.enrolled, _opt_utc(e.patch_enrollment.last_checkin)
        ),
        os_patching=None
        if e.os_patching is None
        else OsPatchEvidence(
            e.os_patching.os_release,
            e.os_patching.vendor_supported,
            tuple(_patch(p) for p in e.os_patching.missing),
            _vulns(e.os_patching.vulnerabilities),
            _utc(e.os_patching.reported_at),
        ),
        third_party_patching=None
        if e.third_party_patching is None
        else ThirdPartyPatchEvidence(
            tuple(
                ThirdPartyFinding(f.product, _patch(f.patch), _vulns(f.vulnerabilities))
                for f in e.third_party_patching.findings
            ),
            _utc(e.third_party_patching.inspected_at),
        ),
        endpoint_protection=None
        if e.endpoint_protection is None
        else EndpointProtectionEvidence(
            e.endpoint_protection.installed, _opt_utc(e.endpoint_protection.last_checkin)
        ),
        backup=None
        if e.backup is None
        else BackupEvidence(
            _opt_utc(e.backup.last_connected),
            tuple(
                BackupDestination(d.name, _opt_utc(d.last_completed)) for d in e.backup.destinations
            ),
        ),
    )
