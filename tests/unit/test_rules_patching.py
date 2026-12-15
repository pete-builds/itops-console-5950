"""R3 patch enrollment, R4 OS patching, R5 third-party patching (US-1.7, US-1.8)."""

from __future__ import annotations

import pytest

from itops_console.baseline.models import (
    DeviceContext,
    MissingPatch,
    OsFamily,
    OsPatchEvidence,
    Outcome,
    PatchEnrollmentEvidence,
    Severity,
    ThirdPartyFinding,
    ThirdPartyPatchEvidence,
    Vulnerability,
)
from itops_console.baseline.rules import (
    evaluate_os_patching,
    evaluate_patch_enrollment,
    evaluate_third_party_patching,
)
from tests.support.builders import NOW, ctx, days_ago, example_policy

POLICY = example_policy()
WIN = ctx(OsFamily.WINDOWS)
MAC = ctx(OsFamily.MACOS, "15.2")


class TestPatchEnrollment:
    rule = POLICY.patch_enrollment

    def test_no_record_fails_not_no_data(self) -> None:
        r = evaluate_patch_enrollment(None, self.rule, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "no_record")

    def test_not_enrolled_fails(self) -> None:
        r = evaluate_patch_enrollment(PatchEnrollmentEvidence(False, None), self.rule, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "not_enrolled")

    def test_enrolled_without_checkin_is_stale(self) -> None:
        r = evaluate_patch_enrollment(PatchEnrollmentEvidence(True, None), self.rule, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.STALE, "no_checkin")

    @pytest.mark.parametrize(("age", "expected"), [(30, Outcome.PASS), (31, Outcome.STALE)])
    def test_checkin_window_boundary(self, age: float, expected: Outcome) -> None:
        ev = PatchEnrollmentEvidence(True, days_ago(age))
        assert evaluate_patch_enrollment(ev, self.rule, WIN, NOW).outcome is expected


def patch(age: float, security: bool = True, severity: Severity = Severity.HIGH) -> MissingPatch:
    return MissingPatch("KB1", "Cumulative update", severity, days_ago(age), security)


def os_ev(
    supported: bool | None = True,
    missing: tuple[MissingPatch, ...] = (),
    vulns: tuple[Vulnerability, ...] = (),
    age: float = 1,
) -> OsPatchEvidence:
    return OsPatchEvidence("24H2", supported, missing, vulns, days_ago(age))


class TestOsPatching:
    rule = POLICY.os_patching

    def run(self, ev: OsPatchEvidence | None) -> tuple[Outcome, str]:
        r = evaluate_os_patching(ev, self.rule, WIN, NOW)
        return r.outcome, r.cause

    def test_no_record(self) -> None:
        assert self.run(None) == (Outcome.NO_DATA, "no_record")

    def test_stale_report(self) -> None:
        assert self.run(os_ev(age=31)) == (Outcome.STALE, "stale_report")

    def test_zero_day_in_stale_report_is_stale_but_listed(self) -> None:
        ev = os_ev(vulns=(Vulnerability("CVE-1", 9.8, False),), age=31)
        r = evaluate_os_patching(ev, self.rule, WIN, NOW)
        assert r.outcome is Outcome.STALE
        assert any("CVE-1" in d.value for d in r.details)

    def test_support_unknown_is_no_data(self) -> None:
        assert self.run(os_ev(supported=None)) == (Outcome.NO_DATA, "support_unknown")

    def test_unsupported_fails(self) -> None:
        assert self.run(os_ev(supported=False)) == (Outcome.FAIL, "unsupported_os")

    @pytest.mark.parametrize(
        ("cvss", "kev", "expected"),
        [(8.9, False, Outcome.PASS), (9.0, False, Outcome.FAIL), (5.0, True, Outcome.FAIL)],
    )
    def test_zero_day_threshold(self, cvss: float, kev: bool, expected: Outcome) -> None:
        assert self.run(os_ev(vulns=(Vulnerability("CVE-2", cvss, kev),)))[0] is expected

    @pytest.mark.parametrize(("age", "expected"), [(30, Outcome.PASS), (30.0001, Outcome.FAIL)])
    def test_security_patch_grace_boundary(self, age: float, expected: Outcome) -> None:
        assert self.run(os_ev(missing=(patch(age),)))[0] is expected

    def test_non_security_patch_never_fails(self) -> None:
        assert self.run(os_ev(missing=(patch(200, security=False),)))[0] is Outcome.PASS

    def test_patches_in_grace_are_listed_on_pass(self) -> None:
        r = evaluate_os_patching(os_ev(missing=(patch(3),)), self.rule, WIN, NOW)
        assert r.outcome is Outcome.PASS and len(r.details) == 1


def finding(
    severity: Severity, age: float, vulns: tuple[Vulnerability, ...] = ()
) -> ThirdPartyFinding:
    return ThirdPartyFinding("Browser", patch(age, severity=severity), vulns)


def tp_ev(*findings: ThirdPartyFinding, age: float = 1) -> ThirdPartyPatchEvidence:
    return ThirdPartyPatchEvidence(tuple(findings), days_ago(age))


class TestThirdParty:
    rule = POLICY.third_party_patching

    def test_no_record(self) -> None:
        r = evaluate_third_party_patching(None, self.rule, WIN, NOW)
        assert r.outcome is Outcome.NO_DATA

    @pytest.mark.parametrize(
        ("os_ctx", "age", "expected"),
        [
            (WIN, 7, Outcome.PASS),
            (WIN, 8, Outcome.STALE),
            (MAC, 30, Outcome.PASS),
            (MAC, 31, Outcome.STALE),
        ],
    )
    def test_inspection_window_per_os(
        self, os_ctx: DeviceContext, age: float, expected: Outcome
    ) -> None:
        r = evaluate_third_party_patching(tp_ev(age=age), self.rule, os_ctx, NOW)
        assert r.outcome is expected

    @pytest.mark.parametrize(("age", "expected"), [(14, Outcome.PASS), (14.0001, Outcome.FAIL)])
    def test_high_patch_grace_boundary(self, age: float, expected: Outcome) -> None:
        r = evaluate_third_party_patching(tp_ev(finding(Severity.HIGH, age)), self.rule, WIN, NOW)
        assert r.outcome is expected

    def test_critical_overdue_fails(self) -> None:
        r = evaluate_third_party_patching(
            tp_ev(finding(Severity.CRITICAL, 20)), self.rule, WIN, NOW
        )
        assert (r.outcome, r.cause) == (Outcome.FAIL, "overdue_patch")

    def test_medium_and_low_never_fail_and_are_listed(self) -> None:
        ev = tp_ev(finding(Severity.MEDIUM, 300), finding(Severity.LOW, 300))
        r = evaluate_third_party_patching(ev, self.rule, WIN, NOW)
        assert r.outcome is Outcome.PASS and len(r.details) == 2

    def test_zero_day_fails_at_any_age(self) -> None:
        ev = tp_ev(finding(Severity.LOW, 0, (Vulnerability("CVE-3", 9.1, False),)))
        r = evaluate_third_party_patching(ev, self.rule, WIN, NOW)
        assert (r.outcome, r.cause) == (Outcome.FAIL, "zero_day")

    def test_failing_findings_are_not_repeated_as_details(self) -> None:
        ev = tp_ev(finding(Severity.HIGH, 20), finding(Severity.MEDIUM, 2))
        r = evaluate_third_party_patching(ev, self.rule, WIN, NOW)
        assert r.outcome is Outcome.FAIL and len(r.details) == 1
