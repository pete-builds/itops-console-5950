"""Testable properties TP-1 to TP-9 (business-logic-model.md; PBT-02, PBT-03)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

from hypothesis import given
from hypothesis import strategies as st

from itops_console.baseline.certification import BLOCKING, score_device
from itops_console.baseline.models import (
    CheckName,
    CheckResult,
    DeviceClass,
    DeviceContext,
    DeviceEvidence,
    DeviceStatus,
    OsFamily,
    Outcome,
    Policy,
    ScreenLockEvidence,
    TdxStatus,
    UnreliableSource,
)
from itops_console.baseline.policy import dump_policy, parse_policy
from itops_console.baseline.rules import (
    apply_unreliable_source,
    evaluate_screen_lock,
    parse_release,
)
from tests.support.builders import NOW, ctx, example_policy
from tests.support.strategies import devices, policies, scorable_devices, screen_lock

SCREEN_LOCK_RULE = example_policy().screen_lock
CERTIFIED_STATUSES = {DeviceStatus.CERTIFIED, DeviceStatus.CERTIFIED_PENDING_VERIFICATION}


@given(devices(), policies())
def test_tp1_outcomes_allowed_and_seven_or_none(ev: DeviceEvidence, policy: Policy) -> None:
    report = score_device(ev, policy, NOW)
    assert len(report.results) in (0, 7)
    assert all(r.outcome in set(Outcome) for r in report.results)
    if report.results:
        assert [r.check for r in report.results] == list(CheckName)


@given(devices() | scorable_devices(), policies())
def test_tp2_non_certified_class_never_certified(ev: DeviceEvidence, policy: Policy) -> None:
    report = score_device(ev, policy, NOW)
    if report.device_class is not None and report.device_class not in policy.certified_classes:
        assert report.status not in CERTIFIED_STATUSES


@given(devices(st.just(TdxStatus.ACTIVE)), policies())
def test_tp3_skipped_checks_not_applicable_for_non_certified(
    ev: DeviceEvidence, policy: Policy
) -> None:
    report = score_device(ev, policy, NOW)
    if report.device_class is not None and report.device_class not in policy.certified_classes:
        for r in report.results:
            if r.check in policy.skip_for_non_certified:
                assert r.outcome is Outcome.NOT_APPLICABLE


@given(devices() | scorable_devices(), policies())
def test_tp4_blocking_outcome_prevents_good_status(ev: DeviceEvidence, policy: Policy) -> None:
    report = score_device(ev, policy, NOW)
    if any(r.outcome in BLOCKING for r in report.results):
        assert report.status not in CERTIFIED_STATUSES | {DeviceStatus.HYGIENE_MET}


@given(screen_lock, st.floats(min_value=0, max_value=400, allow_nan=False))
def test_tp5_older_report_never_turns_stale_into_pass(
    ev: ScreenLockEvidence, extra_days: float
) -> None:
    rule = SCREEN_LOCK_RULE
    before = evaluate_screen_lock(ev, rule, ctx(), NOW)
    older = replace(ev, reported_at=ev.reported_at - timedelta(days=extra_days))
    after = evaluate_screen_lock(older, rule, ctx(), NOW)
    if before.outcome is Outcome.STALE:
        assert after.outcome is Outcome.STALE


@given(devices(st.just(TdxStatus.ACTIVE)) | scorable_devices(), policies())
def test_tp6_unverified_only_where_listed(ev: DeviceEvidence, policy: Policy) -> None:
    report = score_device(ev, policy, NOW)
    device_release = parse_release(ev.os_version)

    def applies(check: CheckName) -> bool:
        for u in policy.unreliable_sources:
            if u.check is not check or u.os is not ev.os:
                continue
            if u.min_release is None:
                return True
            minimum = parse_release(u.min_release)
            if device_release is not None and minimum is not None and device_release >= minimum:
                return True
        return False

    for r in report.results:
        if r.outcome is Outcome.UNVERIFIED:
            assert applies(r.check)
            assert r.source_reliable is False


@given(policies())
def test_tp7_policy_round_trip(policy: Policy) -> None:
    assert parse_policy(dump_policy(policy)) == policy


@given(devices(), policies())
def test_tp8_scoring_is_deterministic(ev: DeviceEvidence, policy: Policy) -> None:
    assert score_device(ev, policy, NOW) == score_device(ev, policy, NOW)


@given(devices(st.sampled_from([TdxStatus.INACTIVE, TdxStatus.ABSENT])), policies())
def test_tp9_inactive_device_is_clean_up_without_results(
    ev: DeviceEvidence, policy: Policy
) -> None:
    report = score_device(ev, policy, NOW)
    assert report.status is DeviceStatus.CLEAN_UP and report.results == ()


def test_g_scorable_generator_reaches_good_statuses() -> None:
    """Control for finding G: the biased generator really produces the statuses TP-2/TP-4 guard."""
    from hypothesis import find, settings

    policy = example_policy()
    for wanted in (
        DeviceStatus.CERTIFIED,
        DeviceStatus.CERTIFIED_PENDING_VERIFICATION,
        DeviceStatus.HYGIENE_MET,
    ):
        find(
            scorable_devices(),
            lambda ev, w=wanted: score_device(ev, policy, NOW).status is w,
            settings=settings(max_examples=5000, database=None, derandomize=True),
        )


_sources = st.lists(
    st.builds(
        UnreliableSource,
        check=st.sampled_from(CheckName),
        os=st.sampled_from(OsFamily),
        min_release=st.none() | st.sampled_from(["24H2", "25H2", "26H1", "next"]),
        note=st.just("n"),
    ),
    max_size=4,
)


@given(
    st.sampled_from(CheckName),
    st.sampled_from(OsFamily),
    st.sampled_from(["11 23H2", "11 24H2", "11 25H2", "11 26H1", "15.2", "10.0.26100"]),
    _sources,
)
def test_tp6_relabeling_respects_os_and_release(
    check: CheckName, os: OsFamily, version: str, sources: list[UnreliableSource]
) -> None:
    """TP-6 aimed at the relabeling step itself (review finding H)."""
    failed = CheckResult(check, Outcome.FAIL, "x", "x")
    device = DeviceContext("D", os, version, DeviceClass.PERSONAL_PRODUCTIVITY)
    result = apply_unreliable_source(failed, device, sources)
    device_release = parse_release(version)
    expected = any(
        u.check is check
        and u.os is os
        and (
            u.min_release is None
            or (
                device_release is not None
                and parse_release(u.min_release) is not None
                and device_release >= parse_release(u.min_release)
            )
        )
        for u in sources
    )
    assert (result.outcome is Outcome.UNVERIFIED) is expected
