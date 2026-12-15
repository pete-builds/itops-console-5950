"""R1 encryption and R2 screen lock (US-1.5, US-1.6): every boundary in business-rules.md."""

from __future__ import annotations

from dataclasses import replace

import pytest

from itops_console.baseline.models import (
    EncryptionEvidence,
    OsFamily,
    Outcome,
    ScreenLockEvidence,
    Volume,
    VolumeKind,
)
from itops_console.baseline.rules import evaluate_encryption, evaluate_screen_lock
from tests.support.builders import NOW, ctx, days_ago, example_policy

POLICY = example_policy()
ENC = POLICY.encryption
SL = POLICY.screen_lock


def volumes(*vols: Volume, age: float = 1) -> EncryptionEvidence:
    return EncryptionEvidence(tuple(vols), days_ago(age))


OS_OK = Volume("C:", VolumeKind.OS, True, True)


class TestEncryption:
    def test_no_record_is_no_data(self) -> None:
        r = evaluate_encryption(None, ENC, ctx(), NOW)
        assert (r.outcome, r.cause) == (Outcome.NO_DATA, "no_record")

    def test_only_removable_volumes_is_no_data(self) -> None:
        ev = volumes(Volume("USB", VolumeKind.REMOVABLE, False, False))
        r = evaluate_encryption(ev, ENC, ctx(), NOW)
        assert (r.outcome, r.cause) == (Outcome.NO_DATA, "no_fixed_volumes")

    def test_empty_volume_list_is_no_data(self) -> None:
        assert evaluate_encryption(volumes(), ENC, ctx(), NOW).outcome is Outcome.NO_DATA

    @pytest.mark.parametrize(("age", "expected"), [(30, Outcome.PASS), (30.0001, Outcome.STALE)])
    def test_freshness_is_inclusive_of_day_30(self, age: float, expected: Outcome) -> None:
        assert evaluate_encryption(volumes(OS_OK, age=age), ENC, ctx(), NOW).outcome is expected

    def test_unencrypted_data_volume_fails_and_is_named(self) -> None:
        ev = volumes(OS_OK, Volume("D:", VolumeKind.FIXED_DATA, False, False))
        r = evaluate_encryption(ev, ENC, ctx(), NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "unencrypted_volume")
        assert "D:" in r.reason

    def test_suspended_protection_fails(self) -> None:
        ev = volumes(Volume("C:", VolumeKind.OS, True, False))
        r = evaluate_encryption(ev, ENC, ctx(), NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "protection_suspended")

    def test_removable_volume_is_ignored(self) -> None:
        ev = volumes(OS_OK, Volume("USB", VolumeKind.REMOVABLE, False, False))
        assert evaluate_encryption(ev, ENC, ctx(), NOW).outcome is Outcome.PASS

    def test_stale_wins_over_unencrypted(self) -> None:
        ev = volumes(Volume("C:", VolumeKind.OS, False, False), age=31)
        assert evaluate_encryption(ev, ENC, ctx(), NOW).outcome is Outcome.STALE


def lock(enabled: bool = True, timeout: int | None = 600, age: float = 1) -> ScreenLockEvidence:
    return ScreenLockEvidence(enabled, timeout, days_ago(age))


WIN = ctx(OsFamily.WINDOWS)
MAC = ctx(OsFamily.MACOS, "15.2")


class TestScreenLockWindows:
    @pytest.mark.parametrize(
        ("timeout", "expected"),
        [
            (0, Outcome.FAIL),
            (1, Outcome.PASS),
            (900, Outcome.PASS),
            (901, Outcome.PASS),
            (1800, Outcome.PASS),
            (1801, Outcome.FAIL),
        ],
    )
    def test_official_timeout_boundaries(self, timeout: int, expected: Outcome) -> None:
        assert evaluate_screen_lock(lock(timeout=timeout), SL, WIN, NOW).outcome is expected

    def test_never_lock_says_never(self) -> None:
        r = evaluate_screen_lock(lock(timeout=0), SL, WIN, NOW)
        assert r.cause == "timeout_out_of_range" and "never" in r.reason

    def test_local_advisory_above_900_but_not_at_900(self) -> None:
        at = evaluate_screen_lock(lock(timeout=900), SL, WIN, NOW)
        above = evaluate_screen_lock(lock(timeout=901), SL, WIN, NOW)
        assert at.advisories == ()
        assert [a.code for a in above.advisories] == ["screen_lock_local_limit"]
        assert above.outcome is Outcome.PASS  # advisory never changes the outcome

    def test_no_local_limit_means_no_advisory(self) -> None:
        rule = replace(SL, local_max_timeout_secs=None)
        assert evaluate_screen_lock(lock(timeout=1700), rule, WIN, NOW).advisories == ()

    def test_disabled_fails(self) -> None:
        r = evaluate_screen_lock(lock(enabled=False), SL, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "disabled")

    def test_no_timeout_is_no_data(self) -> None:
        r = evaluate_screen_lock(lock(timeout=None), SL, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.NO_DATA, "no_timeout")

    def test_no_record_is_no_data(self) -> None:
        assert evaluate_screen_lock(None, SL, WIN, NOW).outcome is Outcome.NO_DATA

    @pytest.mark.parametrize(("age", "expected"), [(30, Outcome.PASS), (31, Outcome.STALE)])
    def test_freshness_day_30_and_31(self, age: float, expected: Outcome) -> None:
        assert evaluate_screen_lock(lock(age=age), SL, WIN, NOW).outcome is expected


class TestScreenLockMacos:
    def test_enabled_passes_whatever_the_timeout(self) -> None:
        assert evaluate_screen_lock(lock(timeout=None), SL, MAC, NOW).outcome is Outcome.PASS

    def test_advisory_above_1800_only(self) -> None:
        at = evaluate_screen_lock(lock(timeout=1800), SL, MAC, NOW)
        above = evaluate_screen_lock(lock(timeout=3600), SL, MAC, NOW)
        assert at.advisories == ()
        assert [a.code for a in above.advisories] == ["screen_lock_macos_timeout"]
        assert above.outcome is Outcome.PASS

    def test_no_macos_advisory_limit_means_no_advisory(self) -> None:
        rule = replace(SL, macos_advisory_timeout_secs=None)
        assert evaluate_screen_lock(lock(timeout=9999), rule, MAC, NOW).advisories == ()

    def test_disabled_fails_before_relabeling(self) -> None:
        assert evaluate_screen_lock(lock(enabled=False), SL, MAC, NOW).outcome is Outcome.FAIL

    def test_timeout_rule_used_when_not_enabled_only(self) -> None:
        rule = replace(SL, macos_enabled_only=False)
        assert evaluate_screen_lock(lock(timeout=3600), rule, MAC, NOW).outcome is Outcome.FAIL
