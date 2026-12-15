"""Pure check rules: evidence, rule and current time in, result out (C3).

Each ``evaluate_*`` function follows the decision table for its check in
``business-rules.md``: applicability is decided by the caller, then "no
record", then freshness, then the check's own rule (R0.1). No function here
reads the clock, performs I/O or calls a model (FR-RULE-0a).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Final

from itops_console.baseline.models import (
    Advisory,
    BackupEvidence,
    BackupRule,
    CheckName,
    CheckResult,
    Detail,
    DeviceContext,
    DeviceEvidence,
    EncryptionEvidence,
    EncryptionRule,
    EndpointProtectionEvidence,
    EndpointProtectionRule,
    MissingPatch,
    OsFamily,
    OsPatchEvidence,
    OsPatchingRule,
    Outcome,
    PatchEnrollmentEvidence,
    PatchEnrollmentRule,
    Policy,
    ScreenLockEvidence,
    ScreenLockRule,
    ThirdPartyPatchEvidence,
    ThirdPartyPatchingRule,
    UnreliableSource,
    VolumeKind,
    Vulnerability,
)

UNRELIABLE_PREFIX: Final = "source known to be unreliable: "
_RELEASE: Final = re.compile(r"(?<![0-9])([0-9]{2})H([12])(?![0-9])")


def is_fresh(reported_at: datetime, window: timedelta, now: datetime) -> bool:
    """True when the report is no older than the window (inclusive, FR-RULE-0c)."""
    return now - reported_at <= window


def _age_text(ts: datetime, now: datetime) -> str:
    return f"{(now - ts).days} days ago"


def _date(ts: datetime) -> str:
    return ts.date().isoformat()


def _result(
    check: CheckName,
    outcome: Outcome,
    reason: str,
    cause: str,
    advisories: Sequence[Advisory] = (),
    details: Sequence[Detail] = (),
) -> CheckResult:
    return CheckResult(
        check=check,
        outcome=outcome,
        reason=reason,
        cause=cause,
        advisories=tuple(advisories),
        details=tuple(details),
    )


def not_applicable(check: CheckName, device_class: str) -> CheckResult:
    """The result for a check the policy does not score for this device class (R0.3)."""
    return _result(
        check, Outcome.NOT_APPLICABLE, f"not scored for {device_class} devices", "class_not_scored"
    )


def _is_zero_day(v: Vulnerability, threshold: float) -> bool:
    return v.kev or v.cvss >= threshold


def _vuln_text(v: Vulnerability) -> str:
    kev = ", known exploited" if v.kev else ""
    return f"{v.cve} (CVSS {v.cvss:.1f}{kev})"


# --- R1 Encryption -----------------------------------------------------------


def evaluate_encryption(
    ev: EncryptionEvidence | None, rule: EncryptionRule, ctx: DeviceContext, now: datetime
) -> CheckResult:
    """Score encryption (FR-RULE-1)."""
    check = CheckName.ENCRYPTION
    if ev is None:
        return _result(check, Outcome.NO_DATA, "no encryption record", "no_record")
    fixed = [v for v in ev.volumes if v.kind is not VolumeKind.REMOVABLE]
    if not fixed:
        return _result(
            check, Outcome.NO_DATA, "encryption record lists no fixed volumes", "no_fixed_volumes"
        )
    if not is_fresh(ev.reported_at, rule.freshness, now):
        return _result(
            check,
            Outcome.STALE,
            f"encryption last reported {_age_text(ev.reported_at, now)}",
            "stale_report",
        )
    unencrypted = [v.name for v in fixed if not v.encrypted]
    if unencrypted:
        return _result(
            check,
            Outcome.FAIL,
            f"volume not encrypted: {', '.join(unencrypted)}",
            "unencrypted_volume",
        )
    suspended = [v.name for v in fixed if not v.protection_on]
    if suspended:
        return _result(
            check,
            Outcome.FAIL,
            f"encryption protection suspended: {', '.join(suspended)}",
            "protection_suspended",
        )
    return _result(check, Outcome.PASS, f"all {len(fixed)} fixed volumes encrypted", "ok")


# --- R2 Screen lock ----------------------------------------------------------


def evaluate_screen_lock(
    ev: ScreenLockEvidence | None, rule: ScreenLockRule, ctx: DeviceContext, now: datetime
) -> CheckResult:
    """Score screen lock with per-OS logic and advisories (FR-RULE-2, FR-RULE-3)."""
    check = CheckName.SCREEN_LOCK
    if ev is None:
        return _result(check, Outcome.NO_DATA, "no screen-lock record", "no_record")
    if not is_fresh(ev.reported_at, rule.freshness, now):
        return _result(
            check,
            Outcome.STALE,
            f"screen lock last reported {_age_text(ev.reported_at, now)}",
            "stale_report",
        )
    if not ev.enabled:
        return _result(check, Outcome.FAIL, "screen lock is not enabled", "disabled")
    if ctx.os is OsFamily.MACOS and rule.macos_enabled_only:
        advisories = []
        limit = rule.macos_advisory_timeout_secs
        if limit is not None and ev.timeout_secs is not None and ev.timeout_secs > limit:
            advisories.append(
                Advisory(
                    "screen_lock_macos_timeout",
                    f"reported timeout {ev.timeout_secs}s is above {limit}s",
                )
            )
        return _result(check, Outcome.PASS, "screen lock is enabled", "ok", advisories)
    if ev.timeout_secs is None:
        return _result(
            check, Outcome.NO_DATA, "screen lock enabled but no timeout reported", "no_timeout"
        )
    if ev.timeout_secs <= 0 or ev.timeout_secs > rule.max_timeout_secs:
        shown = "never" if ev.timeout_secs <= 0 else f"{ev.timeout_secs}s"
        return _result(
            check,
            Outcome.FAIL,
            f"timeout {shown} is outside 1 to {rule.max_timeout_secs}s",
            "timeout_out_of_range",
        )
    advisories = []
    local = rule.local_max_timeout_secs
    if local is not None and ev.timeout_secs > local:
        advisories.append(
            Advisory(
                "screen_lock_local_limit",
                f"timeout {ev.timeout_secs}s is above the local {local}s limit",
            )
        )
    return _result(check, Outcome.PASS, f"timeout {ev.timeout_secs}s", "ok", advisories)


# --- R3 Patch enrollment -----------------------------------------------------


def evaluate_patch_enrollment(
    ev: PatchEnrollmentEvidence | None,
    rule: PatchEnrollmentRule,
    ctx: DeviceContext,
    now: datetime,
) -> CheckResult:
    """Score patch enrollment; no record is a failure (FR-RULE-4)."""
    check = CheckName.PATCH_ENROLLMENT
    if ev is None:
        return _result(
            check, Outcome.FAIL, "not enrolled in the central patch tool (no record)", "no_record"
        )
    if not ev.enrolled:
        return _result(
            check, Outcome.FAIL, "not enrolled in the central patch tool", "not_enrolled"
        )
    if ev.last_checkin is None:
        return _result(check, Outcome.STALE, "enrolled but never checked in", "no_checkin")
    if not is_fresh(ev.last_checkin, rule.checkin_window, now):
        return _result(
            check,
            Outcome.STALE,
            f"last patch-tool check-in {_age_text(ev.last_checkin, now)}",
            "stale_report",
        )
    return _result(check, Outcome.PASS, f"checked in {_age_text(ev.last_checkin, now)}", "ok")


# --- R4 OS patching ----------------------------------------------------------


def _patch_detail(p: MissingPatch, now: datetime) -> Detail:
    return Detail(
        "missing patch",
        f"{p.patch_id} {p.title} ({p.severity.value}, published {_date(p.published_at)}, "
        f"{(now - p.published_at).days} days)",
    )


def evaluate_os_patching(
    ev: OsPatchEvidence | None, rule: OsPatchingRule, ctx: DeviceContext, now: datetime
) -> CheckResult:
    """Score OS patching, support status and zero days (FR-RULE-5)."""
    check = CheckName.OS_PATCHING
    if ev is None:
        return _result(check, Outcome.NO_DATA, "no OS patch record", "no_record")
    zero_days = [v for v in ev.vulnerabilities if _is_zero_day(v, rule.zero_day_cvss)]
    if not is_fresh(ev.reported_at, rule.freshness, now):
        details = [Detail("zero-day in stale report", _vuln_text(v)) for v in zero_days]
        return _result(
            check,
            Outcome.STALE,
            f"OS patch data last reported {_age_text(ev.reported_at, now)}",
            "stale_report",
            details=details,
        )
    if ev.vendor_supported is None:
        return _result(
            check,
            Outcome.NO_DATA,
            f"vendor support unknown for {ev.os_release}",
            "support_unknown",
        )
    if not ev.vendor_supported and rule.unsupported_os_fails:
        return _result(
            check,
            Outcome.FAIL,
            f"OS release {ev.os_release} is no longer supported by the vendor",
            "unsupported_os",
        )
    if zero_days:
        return _result(
            check,
            Outcome.FAIL,
            "unpatched zero-day: " + ", ".join(_vuln_text(v) for v in zero_days),
            "zero_day",
        )
    overdue = [
        p for p in ev.missing if p.security and now - p.published_at > rule.security_patch_grace
    ]
    if overdue:
        return _result(
            check,
            Outcome.FAIL,
            f"security patch overdue (more than {rule.security_patch_grace.days} days): "
            + ", ".join(p.patch_id for p in overdue),
            "overdue_security_patch",
            details=[_patch_detail(p, now) for p in overdue],
        )
    return _result(
        check,
        Outcome.PASS,
        f"OS release {ev.os_release} supported and patched",
        "ok",
        details=[_patch_detail(p, now) for p in ev.missing],
    )


# --- R5 Third-party patching -------------------------------------------------


def evaluate_third_party_patching(
    ev: ThirdPartyPatchEvidence | None,
    rule: ThirdPartyPatchingRule,
    ctx: DeviceContext,
    now: datetime,
) -> CheckResult:
    """Score third-party patching by severity and age (FR-RULE-6)."""
    check = CheckName.THIRD_PARTY_PATCHING
    if ev is None:
        return _result(check, Outcome.NO_DATA, "no third-party patch record", "no_record")
    window = (
        rule.windows_inspection_window
        if ctx.os is OsFamily.WINDOWS
        else rule.macos_inspection_window
    )
    if not is_fresh(ev.inspected_at, window, now):
        stale_zero_days = [
            Detail("zero-day in stale report", f"{f.product}: {_vuln_text(v)}")
            for f in ev.findings
            for v in f.vulnerabilities
            if _is_zero_day(v, rule.zero_day_cvss)
        ]
        return _result(
            check,
            Outcome.STALE,
            f"last third-party inspection {_age_text(ev.inspected_at, now)}",
            "stale_report",
            details=stale_zero_days,
        )
    zero_day = [
        f
        for f in ev.findings
        if any(_is_zero_day(v, rule.zero_day_cvss) for v in f.vulnerabilities)
    ]
    overdue = [
        f
        for f in ev.findings
        if f.patch.severity in rule.failing_severities
        and now - f.patch.published_at > rule.grace
        and f not in zero_day
    ]
    failing = zero_day + overdue
    details = [
        Detail("missing patch", f"{f.product}: " + _patch_detail(f.patch, now).value)
        for f in ev.findings
        if f not in failing
    ]
    if zero_day:
        return _result(
            check,
            Outcome.FAIL,
            "unpatched zero-day in: " + ", ".join(f.product for f in zero_day),
            "zero_day",
            details=details,
        )
    if overdue:
        return _result(
            check,
            Outcome.FAIL,
            f"critical or high patch overdue (more than {rule.grace.days} days): "
            + ", ".join(f.product for f in overdue),
            "overdue_patch",
            details=details,
        )
    return _result(check, Outcome.PASS, "no overdue critical or high patch", "ok", details=details)


# --- R6 Endpoint protection --------------------------------------------------


def evaluate_endpoint_protection(
    ev: EndpointProtectionEvidence | None,
    rule: EndpointProtectionRule,
    ctx: DeviceContext,
    now: datetime,
) -> CheckResult:
    """Score the endpoint protection agent's presence and check-in (FR-RULE-7)."""
    check = CheckName.ENDPOINT_PROTECTION
    if ev is None or not ev.installed:
        return _result(check, Outcome.NO_DATA, "agent missing or broken", "agent_missing")
    if ev.last_checkin is None:
        return _result(
            check, Outcome.STALE, "agent installed but never checked in", "stale_checkin"
        )
    if not is_fresh(ev.last_checkin, rule.checkin_window, now):
        return _result(
            check,
            Outcome.STALE,
            f"agent last checked in {_age_text(ev.last_checkin, now)}",
            "stale_checkin",
        )
    return _result(check, Outcome.PASS, f"agent checked in {_age_text(ev.last_checkin, now)}", "ok")


# --- R7 Backup ---------------------------------------------------------------


def evaluate_backup(
    ev: BackupEvidence | None, rule: BackupRule, ctx: DeviceContext, now: datetime
) -> CheckResult:
    """Score backup connection, with the last-completed advisory and details (FR-RULE-8)."""
    check = CheckName.BACKUP
    if ev is None:
        return _result(check, Outcome.NO_DATA, "no backup record", "no_record")
    details = [
        Detail(
            f"last completed: {d.name}",
            _date(d.last_completed) if d.last_completed is not None else "never",
        )
        for d in ev.destinations
    ]
    completed = [d.last_completed for d in ev.destinations if d.last_completed is not None]
    advisories = []
    if not completed:
        advisories.append(Advisory("backup_last_completed", "no backup has ever completed"))
    else:
        latest = max(completed)
        if not is_fresh(latest, rule.completed_advisory_window, now):
            advisories.append(
                Advisory(
                    "backup_last_completed",
                    f"last completed backup {_age_text(latest, now)}",
                )
            )
    if ev.last_connected is None or not is_fresh(ev.last_connected, rule.connected_window, now):
        when = "never" if ev.last_connected is None else _age_text(ev.last_connected, now)
        return _result(
            check,
            Outcome.FAIL,
            f"backup client last connected {when}",
            "not_connected",
            advisories,
            details,
        )
    return _result(
        check,
        Outcome.PASS,
        f"backup client connected {_age_text(ev.last_connected, now)}",
        "ok",
        advisories,
        details,
    )


# --- R0.4 Unreliable sources -------------------------------------------------


def parse_release(text: str) -> tuple[int, int] | None:
    """Parse a YYH1 or YYH2 release found in text into (year, half), or None (Q4)."""
    match = _RELEASE.search(text)
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def apply_unreliable_source(
    result: CheckResult, ctx: DeviceContext, sources: Sequence[UnreliableSource]
) -> CheckResult:
    """Turn a fail from a listed unreliable source into unverified, with the label (FR-RULE-0d)."""
    if result.outcome is not Outcome.FAIL:
        return result
    extra: list[Detail] = []
    for source in sources:
        if source.check is not result.check or source.os is not ctx.os:
            continue
        if source.min_release is not None:
            device = parse_release(ctx.os_version)
            minimum = parse_release(source.min_release)
            if device is None or minimum is None:
                # This source cannot be compared: treat it as reliable, keep checking (R0.4).
                note = Detail("release not comparable", ctx.os_version)
                if note not in extra:
                    extra.append(note)
                continue
            if device < minimum:
                continue
        return replace(
            result,
            outcome=Outcome.UNVERIFIED,
            reason=f"{UNRELIABLE_PREFIX}{result.reason}",
            source_reliable=False,
            details=(*result.details, *extra, Detail("unreliable source", source.note)),
        )
    if extra:
        return replace(result, details=(*result.details, *extra))
    return result


# --- The rule table (NFR design Q3) ------------------------------------------

type RuleFn = Callable[[DeviceEvidence, Policy, DeviceContext, datetime], CheckResult]

RULES: Final[Mapping[CheckName, RuleFn]] = {
    CheckName.ENCRYPTION: lambda e, p, c, n: evaluate_encryption(e.encryption, p.encryption, c, n),
    CheckName.SCREEN_LOCK: lambda e, p, c, n: evaluate_screen_lock(
        e.screen_lock, p.screen_lock, c, n
    ),
    CheckName.PATCH_ENROLLMENT: lambda e, p, c, n: evaluate_patch_enrollment(
        e.patch_enrollment, p.patch_enrollment, c, n
    ),
    CheckName.OS_PATCHING: lambda e, p, c, n: evaluate_os_patching(
        e.os_patching, p.os_patching, c, n
    ),
    CheckName.THIRD_PARTY_PATCHING: lambda e, p, c, n: evaluate_third_party_patching(
        e.third_party_patching, p.third_party_patching, c, n
    ),
    CheckName.ENDPOINT_PROTECTION: lambda e, p, c, n: evaluate_endpoint_protection(
        e.endpoint_protection, p.endpoint_protection, c, n
    ),
    CheckName.BACKUP: lambda e, p, c, n: evaluate_backup(e.backup, p.backup, c, n),
}
