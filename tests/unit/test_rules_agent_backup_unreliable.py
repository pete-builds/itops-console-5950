"""R6 endpoint protection, R7 backup (US-1.9), R0.2 freshness and R0.4 unreliable sources."""

from __future__ import annotations

from datetime import timedelta

import pytest

from itops_console.baseline.models import (
    BackupDestination,
    BackupEvidence,
    CheckName,
    CheckResult,
    EndpointProtectionEvidence,
    OsFamily,
    Outcome,
    UnreliableSource,
)
from itops_console.baseline.rules import (
    apply_unreliable_source,
    evaluate_backup,
    evaluate_endpoint_protection,
    is_fresh,
    parse_release,
)
from tests.support.builders import NOW, ctx, days_ago, example_policy

POLICY = example_policy()
WIN = ctx(OsFamily.WINDOWS)


class TestEndpointProtection:
    rule = POLICY.endpoint_protection

    @pytest.mark.parametrize("ev", [None, EndpointProtectionEvidence(False, None)])
    def test_missing_or_not_installed_is_no_data(
        self, ev: EndpointProtectionEvidence | None
    ) -> None:
        r = evaluate_endpoint_protection(ev, self.rule, WIN, NOW)
        assert (r.outcome, r.cause, r.reason) == (
            Outcome.NO_DATA,
            "agent_missing",
            "agent missing or broken",
        )

    def test_installed_never_checked_in_is_stale(self) -> None:
        ev = EndpointProtectionEvidence(True, None)
        assert evaluate_endpoint_protection(ev, self.rule, WIN, NOW).outcome is Outcome.STALE

    @pytest.mark.parametrize(("age", "expected"), [(14, Outcome.PASS), (15, Outcome.STALE)])
    def test_checkin_window_boundary(self, age: float, expected: Outcome) -> None:
        ev = EndpointProtectionEvidence(True, days_ago(age))
        assert evaluate_endpoint_protection(ev, self.rule, WIN, NOW).outcome is expected


class TestBackup:
    rule = POLICY.backup

    def test_no_record(self) -> None:
        assert evaluate_backup(None, self.rule, WIN, NOW).outcome is Outcome.NO_DATA

    @pytest.mark.parametrize(("age", "expected"), [(30, Outcome.PASS), (31, Outcome.FAIL)])
    def test_connected_window_boundary(self, age: float, expected: Outcome) -> None:
        ev = BackupEvidence(days_ago(age), (BackupDestination("Cloud", days_ago(1)),))
        assert evaluate_backup(ev, self.rule, WIN, NOW).outcome is expected

    def test_never_connected_fails(self) -> None:
        ev = BackupEvidence(None, ())
        r = evaluate_backup(ev, self.rule, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "not_connected") and "never" in r.reason

    def test_old_completion_is_advisory_only(self) -> None:
        ev = BackupEvidence(days_ago(1), (BackupDestination("Cloud", days_ago(45)),))
        r = evaluate_backup(ev, self.rule, WIN, NOW)
        assert r.outcome is Outcome.PASS
        assert [a.code for a in r.advisories] == ["backup_last_completed"]

    def test_completion_on_day_30_has_no_advisory(self) -> None:
        ev = BackupEvidence(days_ago(1), (BackupDestination("Cloud", days_ago(30)),))
        assert evaluate_backup(ev, self.rule, WIN, NOW).advisories == ()

    def test_never_completed_is_advised_and_every_destination_shown(self) -> None:
        ev = BackupEvidence(
            days_ago(1), (BackupDestination("A", None), BackupDestination("B", None))
        )
        r = evaluate_backup(ev, self.rule, WIN, NOW)
        assert r.advisories[0].message == "no backup has ever completed"
        assert [d.value for d in r.details] == ["never", "never"]

    def test_most_recent_destination_decides_the_advisory(self) -> None:
        ev = BackupEvidence(
            days_ago(1),
            (BackupDestination("Old", days_ago(90)), BackupDestination("New", days_ago(2))),
        )
        assert evaluate_backup(ev, self.rule, WIN, NOW).advisories == ()


def test_is_fresh_is_inclusive() -> None:
    window = timedelta(days=30)
    assert is_fresh(days_ago(30), window, NOW)
    assert not is_fresh(days_ago(30) - timedelta(seconds=1), window, NOW)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("25H2", (25, 2)), ("Windows 11 24H1", (24, 1)), ("15.2", None), ("125H2", None)],
)
def test_parse_release(text: str, expected: tuple[int, int] | None) -> None:
    assert parse_release(text) == expected


def fail(check: CheckName) -> CheckResult:
    return CheckResult(check, Outcome.FAIL, "it failed", "x")


SOURCES = POLICY.unreliable_sources


class TestUnreliableSources:
    def test_macos_screen_lock_fail_becomes_unverified(self) -> None:
        r = apply_unreliable_source(
            fail(CheckName.SCREEN_LOCK), ctx(OsFamily.MACOS, "15.2"), SOURCES
        )
        assert r.outcome is Outcome.UNVERIFIED and r.source_reliable is False
        assert r.reason == "source known to be unreliable: it failed"

    def test_windows_screen_lock_fail_is_unchanged(self) -> None:
        r = apply_unreliable_source(fail(CheckName.SCREEN_LOCK), WIN, SOURCES)
        assert r.outcome is Outcome.FAIL

    @pytest.mark.parametrize(
        ("release", "expected"),
        [
            ("11 24H2", Outcome.FAIL),
            ("11 25H2", Outcome.UNVERIFIED),
            ("11 26H1", Outcome.UNVERIFIED),
        ],
    )
    def test_windows_os_patching_from_25h2(self, release: str, expected: Outcome) -> None:
        r = apply_unreliable_source(fail(CheckName.OS_PATCHING), ctx(os_version=release), SOURCES)
        assert r.outcome is expected

    def test_unparseable_release_stays_reliable_with_a_detail(self) -> None:
        r = apply_unreliable_source(fail(CheckName.OS_PATCHING), ctx(os_version="11"), SOURCES)
        assert r.outcome is Outcome.FAIL
        assert r.details[-1].label == "release not comparable"

    def test_unparseable_policy_release_stays_reliable(self) -> None:
        source = UnreliableSource(CheckName.OS_PATCHING, OsFamily.WINDOWS, "next", "x")
        r = apply_unreliable_source(fail(CheckName.OS_PATCHING), WIN, (source,))
        assert r.outcome is Outcome.FAIL

    def test_only_fail_is_relabeled(self) -> None:
        passed = CheckResult(CheckName.SCREEN_LOCK, Outcome.PASS, "ok", "ok")
        assert apply_unreliable_source(passed, ctx(OsFamily.MACOS, "15.2"), SOURCES) is passed


class TestReviewFindings:
    """Regression tests for review findings A, B, C, I (2026-12-15)."""

    def test_a_zero_day_in_stale_third_party_report_is_listed(self) -> None:
        from itops_console.baseline.models import (
            MissingPatch,
            Severity,
            ThirdPartyFinding,
            ThirdPartyPatchEvidence,
            Vulnerability,
        )
        from itops_console.baseline.rules import evaluate_third_party_patching

        patch = MissingPatch("P1", "Update", Severity.HIGH, days_ago(3), True)
        finding = ThirdPartyFinding("Browser", patch, (Vulnerability("CVE-X", 9.8, True),))
        ev = ThirdPartyPatchEvidence((finding,), days_ago(8))
        r = evaluate_third_party_patching(ev, POLICY.third_party_patching, WIN, NOW)
        assert r.outcome is Outcome.STALE
        assert [d.label for d in r.details] == ["zero-day in stale report"]
        assert "CVE-X" in r.details[0].value

    def test_b_unparseable_source_does_not_stop_later_sources(self) -> None:
        sources = (
            UnreliableSource(CheckName.OS_PATCHING, OsFamily.WINDOWS, "25H2", "release-bound"),
            UnreliableSource(CheckName.OS_PATCHING, OsFamily.WINDOWS, None, "always"),
        )
        r = apply_unreliable_source(
            fail(CheckName.OS_PATCHING), ctx(os_version="10.0.26100"), sources
        )
        assert r.outcome is Outcome.UNVERIFIED
        labels = [d.label for d in r.details]
        assert "release not comparable" in labels and "unreliable source" in labels

    def test_c_exact_prefix_and_note_as_detail(self) -> None:
        r = apply_unreliable_source(
            fail(CheckName.SCREEN_LOCK), ctx(OsFamily.MACOS, "15.2"), SOURCES
        )
        assert r.reason == "source known to be unreliable: it failed"
        assert r.details[-1].label == "unreliable source"
        assert r.details[-1].value == "publisher marks macOS screen-lock data inaccurate"

    def test_i_unsupported_os_passes_when_flag_is_off(self) -> None:
        from dataclasses import replace

        from itops_console.baseline.models import OsPatchEvidence
        from itops_console.baseline.rules import evaluate_os_patching

        rule = replace(POLICY.os_patching, unsupported_os_fails=False)
        ev = OsPatchEvidence("22H2", False, (), (), days_ago(1))
        assert evaluate_os_patching(ev, rule, WIN, NOW).outcome is Outcome.PASS
