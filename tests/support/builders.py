"""Example-test builders: a fixed clock, the example policy and default evidence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from itops_console.baseline.models import (
    BackupDestination,
    BackupEvidence,
    DeviceClass,
    DeviceContext,
    DeviceEvidence,
    EncryptionEvidence,
    EndpointProtectionEvidence,
    OsFamily,
    OsPatchEvidence,
    PatchEnrollmentEvidence,
    Policy,
    ScreenLockEvidence,
    TdxStatus,
    ThirdPartyPatchEvidence,
    Volume,
    VolumeKind,
)
from itops_console.baseline.policy import parse_policy

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
EXAMPLE_POLICY_PATH = Path(__file__).resolve().parents[2] / "policy" / "baseline.example.yaml"


def days_ago(n: float) -> datetime:
    return NOW - timedelta(days=n)


def example_policy() -> Policy:
    return parse_policy(EXAMPLE_POLICY_PATH.read_text(encoding="utf-8"))


def ctx(
    os: OsFamily = OsFamily.WINDOWS,
    os_version: str = "11 24H2",
    device_class: DeviceClass = DeviceClass.PERSONAL_PRODUCTIVITY,
) -> DeviceContext:
    return DeviceContext("DEV-1", os, os_version, device_class)


def healthy_evidence(
    os: OsFamily = OsFamily.WINDOWS,
    os_version: str = "11 24H2",
    k2_class: DeviceClass | None = DeviceClass.PERSONAL_PRODUCTIVITY,
    tdx_status: TdxStatus = TdxStatus.ACTIVE,
    device_id: str = "DEV-1",
) -> DeviceEvidence:
    """A device that passes every check under the example policy."""
    recent = days_ago(1)
    return DeviceEvidence(
        device_id=device_id,
        hostname="host-1",
        os=os,
        os_version=os_version,
        k2_class=k2_class,
        tdx_class=None,
        tdx_status=tdx_status,
        encryption=EncryptionEvidence((Volume("C:", VolumeKind.OS, True, True),), recent),
        screen_lock=ScreenLockEvidence(True, 600, recent),
        patch_enrollment=PatchEnrollmentEvidence(True, recent),
        os_patching=OsPatchEvidence("24H2", True, (), (), recent),
        third_party_patching=ThirdPartyPatchEvidence((), recent),
        endpoint_protection=EndpointProtectionEvidence(True, recent),
        backup=BackupEvidence(recent, (BackupDestination("Cloud", recent),)),
    )
