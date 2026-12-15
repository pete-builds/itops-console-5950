"""Load, validate and serialize the baseline policy file (C2).

The policy file is the only external input to the baseline core. It is read
with ``yaml.safe_load`` and validated by a boundary model that refuses
unknown keys and out-of-range values (business rules P1 to P6, MS-5).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Any, Final

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    StringConstraints,
    ValidationError,
    model_validator,
)

from itops_console.baseline.models import (
    BackupRule,
    CheckName,
    DeviceClass,
    EncryptionRule,
    EndpointProtectionRule,
    OsFamily,
    OsPatchingRule,
    PatchEnrollmentRule,
    Policy,
    ScreenLockRule,
    Severity,
    ThirdPartyPatchingRule,
    UnreliableSource,
)

MAX_POLICY_BYTES: Final = 64 * 1024
MAX_OVERRIDES: Final = 5000

# Strict types (P3): a YAML number for numbers, a YAML boolean for flags.
# True is not 1 day, and the text "30" or "no" is refused.
MAX_REASON_CHARS: Final = 1000
MAX_KEY_SHOWN: Final = 64
Days = Annotated[StrictInt, Field(ge=1, le=365)]
TimeoutSecs = Annotated[StrictInt, Field(ge=1, le=86_400)]
Cvss = Annotated[StrictFloat | StrictInt, Field(ge=0.0, le=10.0)]
ShortText = Annotated[StrictStr, StringConstraints(min_length=1, max_length=200)]
DeviceId = Annotated[StrictStr, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,64}$")]
Release = Annotated[StrictStr, StringConstraints(pattern=r"^[0-9]{2}H[12]$")]


class PolicyError(ValueError):
    """The policy file is invalid; ``reason`` says why, without echoing its content."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _ClassFile(_Strict):
    certify: StrictBool


class _EncryptionFile(_Strict):
    freshness_days: Days


class _ScreenLockFile(_Strict):
    freshness_days: Days
    max_timeout_secs: TimeoutSecs
    local_max_timeout_secs: TimeoutSecs | None = None
    macos_enabled_only: StrictBool = True
    macos_advisory_timeout_secs: TimeoutSecs | None = None

    @model_validator(mode="after")
    def _local_not_looser(self) -> _ScreenLockFile:
        if (
            self.local_max_timeout_secs is not None
            and self.local_max_timeout_secs > self.max_timeout_secs
        ):
            raise ValueError("local_max_timeout_secs must not exceed max_timeout_secs")
        return self


class _PatchEnrollmentFile(_Strict):
    checkin_days: Days


class _OsPatchingFile(_Strict):
    freshness_days: Days
    grace_days: Days
    zero_day_cvss: Cvss = 9.0
    unsupported_os_fails: StrictBool = True


class _ThirdPartyFile(_Strict):
    windows_inspection_days: Days
    macos_inspection_days: Days
    grace_days: Days
    failing_severities: list[Severity] = Field(min_length=1, max_length=4)
    zero_day_cvss: Cvss = 9.0


class _EndpointProtectionFile(_Strict):
    checkin_days: Days


class _BackupFile(_Strict):
    last_connected_days: Days
    last_completed_advisory_days: Days


class _ChecksFile(_Strict):
    encryption: _EncryptionFile
    screen_lock: _ScreenLockFile
    patch_enrollment: _PatchEnrollmentFile
    os_patching: _OsPatchingFile
    third_party_patching: _ThirdPartyFile
    endpoint_protection: _EndpointProtectionFile
    backup: _BackupFile


class _UnreliableFile(_Strict):
    check: CheckName
    os: OsFamily
    min_release: Release | None = None
    note: ShortText


class _PolicyFile(_Strict):
    version: Annotated[StrictInt, Field(ge=1, le=1)]
    device_classes: dict[DeviceClass, _ClassFile]
    non_certified_classes_skip: list[CheckName] = Field(default_factory=list, max_length=7)
    checks: _ChecksFile
    unreliable_sources: list[_UnreliableFile] = Field(default_factory=list, max_length=50)
    class_overrides: dict[DeviceId, DeviceClass] = Field(
        default_factory=dict, max_length=MAX_OVERRIDES
    )

    @model_validator(mode="after")
    def _every_class_declared(self) -> _PolicyFile:
        missing = set(DeviceClass) - set(self.device_classes)
        if missing:
            names = ", ".join(sorted(c.value for c in missing))
            raise ValueError(f"device_classes must declare every class; missing: {names}")
        return self


def _days(n: int) -> timedelta:
    return timedelta(days=n)


def _shown_key(part: object) -> str:
    """A key as written only if short and printable; otherwise <key> (P5)."""
    text = str(part)
    if len(text) <= MAX_KEY_SHOWN and text.isprintable():
        return text
    return "<key>"


def _format_errors(err: ValidationError) -> str:
    parts = []
    for item in err.errors(include_input=False, include_url=False):
        path = ".".join(_shown_key(p) for p in item["loc"]) or "(top level)"
        parts.append(f"{path}: {item['msg']}")
    reason = "; ".join(parts)
    if len(reason) > MAX_REASON_CHARS:
        reason = reason[: MAX_REASON_CHARS - 3] + "..."
    return reason


def _to_policy(f: _PolicyFile) -> Policy:
    c = f.checks
    return Policy(
        version=f.version,
        certified_classes=frozenset(k for k, v in f.device_classes.items() if v.certify),
        skip_for_non_certified=frozenset(f.non_certified_classes_skip),
        encryption=EncryptionRule(freshness=_days(c.encryption.freshness_days)),
        screen_lock=ScreenLockRule(
            freshness=_days(c.screen_lock.freshness_days),
            max_timeout_secs=c.screen_lock.max_timeout_secs,
            local_max_timeout_secs=c.screen_lock.local_max_timeout_secs,
            macos_enabled_only=c.screen_lock.macos_enabled_only,
            macos_advisory_timeout_secs=c.screen_lock.macos_advisory_timeout_secs,
        ),
        patch_enrollment=PatchEnrollmentRule(checkin_window=_days(c.patch_enrollment.checkin_days)),
        os_patching=OsPatchingRule(
            freshness=_days(c.os_patching.freshness_days),
            security_patch_grace=_days(c.os_patching.grace_days),
            zero_day_cvss=c.os_patching.zero_day_cvss,
            unsupported_os_fails=c.os_patching.unsupported_os_fails,
        ),
        third_party_patching=ThirdPartyPatchingRule(
            windows_inspection_window=_days(c.third_party_patching.windows_inspection_days),
            macos_inspection_window=_days(c.third_party_patching.macos_inspection_days),
            grace=_days(c.third_party_patching.grace_days),
            failing_severities=frozenset(c.third_party_patching.failing_severities),
            zero_day_cvss=c.third_party_patching.zero_day_cvss,
        ),
        endpoint_protection=EndpointProtectionRule(
            checkin_window=_days(c.endpoint_protection.checkin_days)
        ),
        backup=BackupRule(
            connected_window=_days(c.backup.last_connected_days),
            completed_advisory_window=_days(c.backup.last_completed_advisory_days),
        ),
        unreliable_sources=tuple(
            UnreliableSource(check=u.check, os=u.os, min_release=u.min_release, note=u.note)
            for u in f.unreliable_sources
        ),
        class_overrides=dict(f.class_overrides),
    )


def parse_policy(text: str) -> Policy:
    """Parse policy YAML with yaml.safe_load and validate it; raise PolicyError with the reason."""
    if len(text.encode("utf-8")) > MAX_POLICY_BYTES:
        raise PolicyError(f"policy file is larger than {MAX_POLICY_BYTES} bytes")
    try:
        raw: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PolicyError(f"policy file is not valid safe YAML ({type(exc).__name__})") from None
    except RecursionError:
        raise PolicyError("policy file nests too deeply") from None
    if not isinstance(raw, dict):
        raise PolicyError("policy file must be a mapping at the top level")
    try:
        validated = _PolicyFile.model_validate(raw)
    except ValidationError as exc:
        raise PolicyError(_format_errors(exc)) from None
    except RecursionError:
        raise PolicyError("policy file nests too deeply") from None
    return _to_policy(validated)


def _whole_days(td: timedelta) -> int:
    return td.days


def dump_policy(policy: Policy) -> str:
    """Serialize a Policy back to YAML text (round-trip property, TST-PBT-3)."""
    sl = policy.screen_lock
    op = policy.os_patching
    tp = policy.third_party_patching
    data: dict[str, Any] = {
        "version": policy.version,
        "device_classes": {
            c.value: {"certify": c in policy.certified_classes} for c in DeviceClass
        },
        "non_certified_classes_skip": [
            c.value for c in CheckName if c in policy.skip_for_non_certified
        ],
        "checks": {
            "encryption": {"freshness_days": _whole_days(policy.encryption.freshness)},
            "screen_lock": {
                "freshness_days": _whole_days(sl.freshness),
                "max_timeout_secs": sl.max_timeout_secs,
                "local_max_timeout_secs": sl.local_max_timeout_secs,
                "macos_enabled_only": sl.macos_enabled_only,
                "macos_advisory_timeout_secs": sl.macos_advisory_timeout_secs,
            },
            "patch_enrollment": {
                "checkin_days": _whole_days(policy.patch_enrollment.checkin_window)
            },
            "os_patching": {
                "freshness_days": _whole_days(op.freshness),
                "grace_days": _whole_days(op.security_patch_grace),
                "zero_day_cvss": op.zero_day_cvss,
                "unsupported_os_fails": op.unsupported_os_fails,
            },
            "third_party_patching": {
                "windows_inspection_days": _whole_days(tp.windows_inspection_window),
                "macos_inspection_days": _whole_days(tp.macos_inspection_window),
                "grace_days": _whole_days(tp.grace),
                "failing_severities": [s.value for s in Severity if s in tp.failing_severities],
                "zero_day_cvss": tp.zero_day_cvss,
            },
            "endpoint_protection": {
                "checkin_days": _whole_days(policy.endpoint_protection.checkin_window)
            },
            "backup": {
                "last_connected_days": _whole_days(policy.backup.connected_window),
                "last_completed_advisory_days": _whole_days(
                    policy.backup.completed_advisory_window
                ),
            },
        },
        "unreliable_sources": [
            {"check": u.check.value, "os": u.os.value, "min_release": u.min_release, "note": u.note}
            for u in policy.unreliable_sources
        ],
        "class_overrides": {k: v.value for k, v in sorted(policy.class_overrides.items())},
    }
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
