"""Shared Hypothesis domain generators for devices, evidence and policies (TST-PBT-4)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import yaml
from hypothesis import strategies as st

from itops_console.baseline.models import (
    BackupDestination,
    BackupEvidence,
    CheckName,
    DeviceClass,
    DeviceEvidence,
    EncryptionEvidence,
    EndpointProtectionEvidence,
    MissingPatch,
    OsFamily,
    OsPatchEvidence,
    PatchEnrollmentEvidence,
    Policy,
    ScreenLockEvidence,
    Severity,
    TdxStatus,
    ThirdPartyFinding,
    ThirdPartyPatchEvidence,
    Volume,
    VolumeKind,
    Vulnerability,
)
from itops_console.baseline.policy import parse_policy
from tests.support.builders import NOW

# Fresh reports (within 30 days) are common, so passing branches are reached often.
ages = st.floats(min_value=0, max_value=30, allow_nan=False) | st.floats(
    min_value=0, max_value=400, allow_nan=False
)


def stamps(now: datetime = NOW) -> st.SearchStrategy[datetime]:
    return ages.map(lambda d: now - timedelta(days=d))


short_text = st.text(alphabet="abcdefghij0123456789", min_size=1, max_size=8)

vulns = st.builds(
    Vulnerability,
    cve=short_text.map(lambda s: f"CVE-{s}"),
    cvss=st.floats(min_value=0, max_value=10, allow_nan=False),
    kev=st.booleans(),
)
patches = st.builds(
    MissingPatch,
    patch_id=short_text,
    title=short_text,
    severity=st.sampled_from(Severity),
    published_at=stamps(),
    security=st.booleans(),
)

encryption = st.builds(
    EncryptionEvidence,
    volumes=st.lists(
        st.builds(Volume, short_text, st.sampled_from(VolumeKind), st.booleans(), st.booleans()),
        max_size=3,
    ).map(tuple),
    reported_at=stamps(),
)
screen_lock = st.builds(
    ScreenLockEvidence,
    enabled=st.booleans(),
    timeout_secs=st.none() | st.integers(min_value=0, max_value=7200),
    reported_at=stamps(),
)
patch_enrollment = st.builds(
    PatchEnrollmentEvidence, enrolled=st.booleans(), last_checkin=st.none() | stamps()
)
os_patching = st.builds(
    OsPatchEvidence,
    os_release=st.sampled_from(["24H2", "25H2", "15.2"]),
    vendor_supported=st.none() | st.booleans(),
    missing=st.lists(patches, max_size=3).map(tuple),
    vulnerabilities=st.lists(vulns, max_size=2).map(tuple),
    reported_at=stamps(),
)
third_party = st.builds(
    ThirdPartyPatchEvidence,
    findings=st.lists(
        st.builds(ThirdPartyFinding, short_text, patches, st.lists(vulns, max_size=2).map(tuple)),
        max_size=3,
    ).map(tuple),
    inspected_at=stamps(),
)
endpoint_protection = st.builds(
    EndpointProtectionEvidence, installed=st.booleans(), last_checkin=st.none() | stamps()
)
backup = st.builds(
    BackupEvidence,
    last_connected=st.none() | stamps(),
    destinations=st.lists(
        st.builds(BackupDestination, short_text, st.none() | stamps()), max_size=3
    ).map(tuple),
)
device_classes = st.none() | st.sampled_from(DeviceClass)


@st.composite
def devices(
    draw: st.DrawFn, tdx_status: st.SearchStrategy[TdxStatus] | None = None
) -> DeviceEvidence:
    os = draw(st.sampled_from(OsFamily))
    return DeviceEvidence(
        device_id=draw(st.sampled_from(["DEV-1", "DEV-2", "DEMO-W-014"])),
        hostname=draw(short_text),
        os=os,
        os_version=draw(
            st.sampled_from(["11 24H2", "11 25H2", "11 26H1"])
            if os is OsFamily.WINDOWS
            else st.sampled_from(["15.2", "14.7"])
        ),
        k2_class=draw(device_classes),
        tdx_class=draw(device_classes),
        tdx_status=draw(tdx_status if tdx_status is not None else st.sampled_from(TdxStatus)),
        encryption=draw(st.none() | encryption),
        screen_lock=draw(st.none() | screen_lock),
        patch_enrollment=draw(st.none() | patch_enrollment),
        os_patching=draw(st.none() | os_patching),
        third_party_patching=draw(st.none() | third_party),
        endpoint_protection=draw(st.none() | endpoint_protection),
        backup=draw(st.none() | backup),
    )


days = st.integers(min_value=1, max_value=365)
timeouts = st.integers(min_value=1, max_value=86_400)
cvss = st.floats(min_value=0, max_value=10, allow_nan=False, allow_infinity=False)


@st.composite
def policy_dicts(draw: st.DrawFn) -> dict[str, Any]:
    """A valid policy file as a dict, within every limit in business rules P2 to P4."""
    max_timeout = draw(timeouts)
    local = draw(st.none() | st.integers(min_value=1, max_value=max_timeout))
    certified = draw(st.sets(st.sampled_from(DeviceClass)))
    return {
        "version": 1,
        "device_classes": {c.value: {"certify": c in certified} for c in DeviceClass},
        "non_certified_classes_skip": [
            c.value for c in draw(st.sets(st.sampled_from(CheckName), max_size=3))
        ],
        "checks": {
            "encryption": {"freshness_days": draw(days)},
            "screen_lock": {
                "freshness_days": draw(days),
                "max_timeout_secs": max_timeout,
                "local_max_timeout_secs": local,
                "macos_enabled_only": draw(st.booleans()),
                "macos_advisory_timeout_secs": draw(st.none() | timeouts),
            },
            "patch_enrollment": {"checkin_days": draw(days)},
            "os_patching": {
                "freshness_days": draw(days),
                "grace_days": draw(days),
                "zero_day_cvss": draw(cvss),
                "unsupported_os_fails": draw(st.booleans()),
            },
            "third_party_patching": {
                "windows_inspection_days": draw(days),
                "macos_inspection_days": draw(days),
                "grace_days": draw(days),
                "failing_severities": [
                    s.value for s in draw(st.sets(st.sampled_from(Severity), min_size=1))
                ],
                "zero_day_cvss": draw(cvss),
            },
            "endpoint_protection": {"checkin_days": draw(days)},
            "backup": {
                "last_connected_days": draw(days),
                "last_completed_advisory_days": draw(days),
            },
        },
        "unreliable_sources": [
            {
                "check": draw(st.sampled_from(CheckName)).value,
                "os": draw(st.sampled_from(OsFamily)).value,
                "min_release": draw(st.none() | st.sampled_from(["24H2", "25H2"])),
                "note": draw(short_text),
            }
            for _ in range(draw(st.integers(min_value=0, max_value=3)))
        ],
        "class_overrides": draw(
            st.dictionaries(
                st.sampled_from(["DEV-1", "DEV-2", "DEMO-W-014"]),
                st.sampled_from(DeviceClass).map(lambda c: c.value),
                max_size=3,
            )
        ),
    }


def policies() -> st.SearchStrategy[Policy]:
    return policy_dicts().map(lambda d: parse_policy(yaml.safe_dump(d)))


@st.composite
def scorable_devices(draw: st.DrawFn) -> DeviceEvidence:
    """Active devices with a class, each check either healthy or random (review finding G).

    Biased toward passing evidence so certified, pending-verification and
    hygiene-met statuses are reached, which plain ``devices()`` almost never does.
    """
    from tests.support.builders import healthy_evidence

    os = draw(st.sampled_from(OsFamily))
    version = "15.2" if os is OsFamily.MACOS else draw(st.sampled_from(["11 24H2", "11 25H2"]))
    base = healthy_evidence(
        os=os,
        os_version=version,
        k2_class=draw(st.sampled_from(DeviceClass)),
        device_id=draw(st.sampled_from(["DEV-1", "DEV-2"])),
    )
    changes = {}
    for name, strategy in [
        ("encryption", encryption),
        ("screen_lock", screen_lock),
        ("patch_enrollment", patch_enrollment),
        ("os_patching", os_patching),
        ("third_party_patching", third_party),
        ("endpoint_protection", endpoint_protection),
        ("backup", backup),
    ]:
        if draw(st.integers(min_value=0, max_value=5)) == 0:
            changes[name] = draw(st.none() | strategy)
    from dataclasses import replace

    return replace(base, **changes)
