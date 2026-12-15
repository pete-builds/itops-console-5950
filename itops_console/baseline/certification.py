"""Device scope, class, status and the one scoring entry point (C4).

``score_device`` is the whole baseline for one device in one pure call:
evidence, policy and the current time in, a report out. The model never
decides an outcome; it receives this report as fixed facts (FR-AGT-1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from itops_console.baseline.models import (
    CheckName,
    CheckResult,
    ClassResolution,
    DeviceClass,
    DeviceContext,
    DeviceEvidence,
    DeviceReport,
    DeviceStatus,
    Outcome,
    Policy,
    TdxStatus,
)
from itops_console.baseline.rules import RULES, apply_unreliable_source, not_applicable

BLOCKING = frozenset({Outcome.FAIL, Outcome.NO_DATA, Outcome.STALE})
_SILENT = frozenset({Outcome.STALE, Outcome.NO_DATA})


def resolve_device_class(
    device_id: str,
    k2_class: DeviceClass | None,
    tdx_class: DeviceClass | None,
    overrides: Mapping[str, DeviceClass],
) -> ClassResolution:
    """Resolve class in the order override, K2, TDX (FR-CLS-1, FR-CLS-2)."""
    override = overrides.get(device_id)
    if override is not None:
        return ClassResolution(override, "override")
    if k2_class is not None:
        return ClassResolution(k2_class, "k2")
    if tdx_class is not None:
        return ClassResolution(tdx_class, "tdx")
    return ClassResolution(None, "none")


def _is_silent(result: CheckResult) -> bool:
    if result.outcome in _SILENT:
        return True
    # Q9: a device that has gone silent has no patch-tool record either.
    return result.check is CheckName.PATCH_ENROLLMENT and result.cause == "no_record"


def is_stopped_reporting(results: Sequence[CheckResult]) -> bool:
    """True when every applicable result is stale or no_data (FR-CERT-4, Q9)."""
    applicable = [r for r in results if r.outcome is not Outcome.NOT_APPLICABLE]
    return bool(applicable) and all(_is_silent(r) for r in applicable)


def device_status(
    device_class: DeviceClass, results: Sequence[CheckResult], policy: Policy
) -> DeviceStatus:
    """One status from the class and the results (FR-CERT-1 to FR-CERT-3)."""
    blocked = any(r.outcome in BLOCKING for r in results)
    unverified = any(r.outcome is Outcome.UNVERIFIED for r in results)
    if device_class in policy.certified_classes:
        if blocked:
            return DeviceStatus.NOT_CERTIFIED
        if unverified:
            return DeviceStatus.CERTIFIED_PENDING_VERIFICATION
        return DeviceStatus.CERTIFIED
    return DeviceStatus.HYGIENE_NOT_MET if blocked else DeviceStatus.HYGIENE_MET


def _require_utc(now: datetime) -> None:
    if now.tzinfo is None or now.utcoffset() != timedelta(0):
        raise ValueError("now must be a timezone-aware UTC datetime")


def score_device(evidence: DeviceEvidence, policy: Policy, now: datetime) -> DeviceReport:
    """Scope, class, every applicable rule, status: the whole device in one pure call."""
    _require_utc(now)

    def report(
        status: DeviceStatus,
        resolution: ClassResolution,
        results: tuple[CheckResult, ...] = (),
        stopped: bool = False,
    ) -> DeviceReport:
        return DeviceReport(
            device_id=evidence.device_id,
            hostname=evidence.hostname,
            os=evidence.os,
            os_version=evidence.os_version,
            device_class=resolution.device_class,
            class_source=resolution.source,
            status=status,
            stopped_reporting=stopped,
            results=results,
            scored_at=now,
        )

    resolution = resolve_device_class(
        evidence.device_id, evidence.k2_class, evidence.tdx_class, policy.class_overrides
    )
    if evidence.tdx_status is not TdxStatus.ACTIVE:
        return report(DeviceStatus.CLEAN_UP, resolution)
    if resolution.device_class is None:
        return report(DeviceStatus.CANNOT_SCORE_CLASS_UNKNOWN, resolution)

    device_class = resolution.device_class
    ctx = DeviceContext(evidence.device_id, evidence.os, evidence.os_version, device_class)
    certified_class = device_class in policy.certified_classes
    results: list[CheckResult] = []
    for check, rule_fn in RULES.items():
        if not certified_class and check in policy.skip_for_non_certified:
            results.append(not_applicable(check, device_class.value))
            continue
        result = rule_fn(evidence, policy, ctx, now)
        results.append(apply_unreliable_source(result, ctx, policy.unreliable_sources))

    final = tuple(results)
    return report(
        device_status(device_class, final, policy),
        resolution,
        final,
        is_stopped_reporting(final),
    )
