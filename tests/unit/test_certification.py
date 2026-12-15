"""Scope, class and device status (US-1.3, US-1.4, US-1.10; C1 to C9; NFR-Q-2)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from itops_console.baseline.certification import (
    device_status,
    is_stopped_reporting,
    resolve_device_class,
    score_device,
)
from itops_console.baseline.models import (
    CheckName,
    CheckResult,
    DeviceClass,
    DeviceStatus,
    OsFamily,
    Outcome,
    ScreenLockEvidence,
    TdxStatus,
)
from tests.support.builders import NOW, days_ago, example_policy, healthy_evidence

POLICY = example_policy()
PP, SHARED, SPECIAL = (
    DeviceClass.PERSONAL_PRODUCTIVITY,
    DeviceClass.SHARED,
    DeviceClass.SPECIAL_PURPOSE,
)


class TestClassResolution:
    def test_override_beats_k2_and_tdx(self) -> None:
        r = resolve_device_class("D1", PP, PP, {"D1": SHARED})
        assert (r.device_class, r.source) == (SHARED, "override")

    def test_k2_beats_tdx(self) -> None:
        assert resolve_device_class("D1", SPECIAL, PP, {}).source == "k2"

    def test_tdx_used_last(self) -> None:
        assert resolve_device_class("D1", None, SHARED, {}).source == "tdx"

    def test_no_class_anywhere(self) -> None:
        r = resolve_device_class("D1", None, None, {})
        assert (r.device_class, r.source) == (None, "none")


class TestScoreDevice:
    def test_healthy_personal_device_is_certified_with_seven_results(self) -> None:
        report = score_device(healthy_evidence(), POLICY, NOW)
        assert report.status is DeviceStatus.CERTIFIED
        assert [r.check for r in report.results] == list(CheckName)
        assert report.scored_at == NOW and report.stopped_reporting is False

    @pytest.mark.parametrize("status", [TdxStatus.INACTIVE, TdxStatus.ABSENT])
    def test_not_active_in_tdx_is_clean_up_and_not_scored(self, status: TdxStatus) -> None:
        report = score_device(healthy_evidence(tdx_status=status, k2_class=None), POLICY, NOW)
        assert report.status is DeviceStatus.CLEAN_UP and report.results == ()

    def test_no_class_cannot_be_scored(self) -> None:
        report = score_device(healthy_evidence(k2_class=None), POLICY, NOW)
        assert report.status is DeviceStatus.CANNOT_SCORE_CLASS_UNKNOWN and report.results == ()

    def test_policy_override_applies(self) -> None:
        ev = healthy_evidence(device_id="DEMO-W-014")
        report = score_device(ev, POLICY, NOW)
        assert (report.device_class, report.class_source) == (SHARED, "override")
        assert report.status is DeviceStatus.HYGIENE_MET

    @pytest.mark.parametrize("cls", [SHARED, SPECIAL])
    def test_non_certified_class_skips_screen_lock_and_is_never_certified(
        self, cls: DeviceClass
    ) -> None:
        ev = replace(healthy_evidence(k2_class=cls), screen_lock=ScreenLockEvidence(False, 0, NOW))
        report = score_device(ev, POLICY, NOW)
        lock = next(r for r in report.results if r.check is CheckName.SCREEN_LOCK)
        assert lock.outcome is Outcome.NOT_APPLICABLE
        assert report.status is DeviceStatus.HYGIENE_MET

    @pytest.mark.parametrize("cls", [SHARED, SPECIAL])
    def test_non_certified_class_is_scored_on_everything_else(self, cls: DeviceClass) -> None:
        ev = replace(healthy_evidence(k2_class=cls), encryption=None)
        assert score_device(ev, POLICY, NOW).status is DeviceStatus.HYGIENE_NOT_MET

    def test_failing_check_blocks_certification(self) -> None:
        ev = replace(healthy_evidence(), endpoint_protection=None)
        assert score_device(ev, POLICY, NOW).status is DeviceStatus.NOT_CERTIFIED

    def test_unreliable_only_gives_pending_verification(self) -> None:
        ev = replace(
            healthy_evidence(OsFamily.MACOS, "15.2"),
            screen_lock=ScreenLockEvidence(False, None, days_ago(1)),
        )
        report = score_device(ev, POLICY, NOW)
        assert report.status is DeviceStatus.CERTIFIED_PENDING_VERIFICATION

    def test_silent_device_is_stopped_reporting(self) -> None:
        ev = replace(
            healthy_evidence(),
            encryption=None,
            screen_lock=None,
            patch_enrollment=None,
            os_patching=None,
            third_party_patching=None,
            endpoint_protection=None,
            backup=None,
        )
        report = score_device(ev, POLICY, NOW)
        assert report.stopped_reporting is True
        assert report.status is DeviceStatus.NOT_CERTIFIED

    def test_naive_now_is_refused(self) -> None:
        with pytest.raises(ValueError, match="UTC"):
            score_device(healthy_evidence(), POLICY, datetime(2026, 12, 15))

    def test_non_utc_now_is_refused(self) -> None:
        eastern = timezone(timedelta(hours=-5))
        with pytest.raises(ValueError, match="UTC"):
            score_device(healthy_evidence(), POLICY, NOW.astimezone(eastern))


def res(check: CheckName, outcome: Outcome, cause: str = "x") -> CheckResult:
    return CheckResult(check, outcome, "r", cause)


class TestStatusAndStoppedReporting:
    @pytest.mark.parametrize("blocking", [Outcome.FAIL, Outcome.NO_DATA, Outcome.STALE])
    def test_each_blocking_outcome_blocks(self, blocking: Outcome) -> None:
        results = [res(CheckName.ENCRYPTION, blocking), res(CheckName.BACKUP, Outcome.PASS)]
        assert device_status(PP, results, POLICY) is DeviceStatus.NOT_CERTIFIED
        assert device_status(SHARED, results, POLICY) is DeviceStatus.HYGIENE_NOT_MET

    def test_unverified_does_not_block_hygiene(self) -> None:
        results = [res(CheckName.OS_PATCHING, Outcome.UNVERIFIED)]
        assert device_status(SHARED, results, POLICY) is DeviceStatus.HYGIENE_MET

    def test_one_reporting_check_means_not_stopped(self) -> None:
        results = [res(CheckName.ENCRYPTION, Outcome.STALE), res(CheckName.BACKUP, Outcome.PASS)]
        assert is_stopped_reporting(results) is False

    def test_patch_enrollment_no_record_counts_as_silent(self) -> None:
        results = [
            res(CheckName.ENCRYPTION, Outcome.NO_DATA),
            res(CheckName.PATCH_ENROLLMENT, Outcome.FAIL, "no_record"),
        ]
        assert is_stopped_reporting(results) is True

    def test_patch_enrollment_not_enrolled_is_not_silent(self) -> None:
        results = [
            res(CheckName.ENCRYPTION, Outcome.NO_DATA),
            res(CheckName.PATCH_ENROLLMENT, Outcome.FAIL, "not_enrolled"),
        ]
        assert is_stopped_reporting(results) is False

    def test_not_applicable_is_ignored_and_empty_is_not_stopped(self) -> None:
        assert is_stopped_reporting([res(CheckName.SCREEN_LOCK, Outcome.NOT_APPLICABLE)]) is False
        assert is_stopped_reporting([]) is False
