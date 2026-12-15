"""Policy loading, limits and the tampered-file misuse story (US-5.4, MS-5; P1 to P6)."""

from __future__ import annotations

from typing import Any

import pytest
import yaml

from itops_console.baseline.models import CheckName, DeviceClass, OsFamily
from itops_console.baseline.policy import (
    MAX_POLICY_BYTES,
    PolicyError,
    dump_policy,
    parse_policy,
)
from tests.support.builders import EXAMPLE_POLICY_PATH, example_policy


def example_dict() -> dict[str, Any]:
    data = yaml.safe_load(EXAMPLE_POLICY_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def refuse(data: Any) -> str:
    with pytest.raises(PolicyError) as info:
        parse_policy(yaml.safe_dump(data))
    return info.value.reason


def test_example_policy_loads_with_expected_values() -> None:
    p = example_policy()
    assert p.certified_classes == {DeviceClass.PERSONAL_PRODUCTIVITY}
    assert p.skip_for_non_certified == {CheckName.SCREEN_LOCK}
    assert p.screen_lock.max_timeout_secs == 1800
    assert p.screen_lock.local_max_timeout_secs == 900
    assert p.endpoint_protection.checkin_window.days == 14
    assert {(u.check, u.os) for u in p.unreliable_sources} == {
        (CheckName.SCREEN_LOCK, OsFamily.MACOS),
        (CheckName.OS_PATCHING, OsFamily.WINDOWS),
    }


def test_example_policy_round_trips() -> None:
    p = example_policy()
    assert parse_policy(dump_policy(p)) == p


def test_threshold_change_needs_only_the_file() -> None:
    data = example_dict()
    data["checks"]["endpoint_protection"]["checkin_days"] = 7
    assert parse_policy(yaml.safe_dump(data)).endpoint_protection.checkin_window.days == 7


class TestMisuseTamperedPolicy:
    def test_python_object_tag_is_refused(self) -> None:
        text = "version: !!python/object/apply:os.system ['echo pwned']\n"
        with pytest.raises(PolicyError, match="not valid safe YAML"):
            parse_policy(text)

    def test_unknown_key_is_refused_with_its_path(self) -> None:
        data = example_dict()
        data["skip_all_checks"] = True
        assert "skip_all_checks" in refuse(data)

    def test_unknown_nested_key_is_refused(self) -> None:
        data = example_dict()
        data["checks"]["backup"]["ignore"] = True
        assert "checks.backup.ignore" in refuse(data)

    @pytest.mark.parametrize("days", [0, 366, 100_000])
    def test_day_window_out_of_range(self, days: int) -> None:
        data = example_dict()
        data["checks"]["encryption"]["freshness_days"] = days
        assert "checks.encryption.freshness_days" in refuse(data)

    def test_timeout_out_of_range(self) -> None:
        data = example_dict()
        data["checks"]["screen_lock"]["max_timeout_secs"] = 0
        assert "max_timeout_secs" in refuse(data)

    def test_local_limit_looser_than_official_is_refused(self) -> None:
        data = example_dict()
        data["checks"]["screen_lock"]["local_max_timeout_secs"] = 3600
        assert "local_max_timeout_secs" in refuse(data)

    def test_cvss_out_of_range(self) -> None:
        data = example_dict()
        data["checks"]["os_patching"]["zero_day_cvss"] = 11
        assert "zero_day_cvss" in refuse(data)

    def test_oversized_file_is_refused_before_parsing(self) -> None:
        with pytest.raises(PolicyError, match="larger than"):
            parse_policy("#" * (MAX_POLICY_BYTES + 1))

    def test_bad_device_id_in_overrides(self) -> None:
        data = example_dict()
        data["class_overrides"] = {"../etc/passwd": "shared"}
        assert "class_overrides" in refuse(data)

    def test_bad_release_format(self) -> None:
        data = example_dict()
        data["unreliable_sources"][1]["min_release"] = "latest"
        assert "min_release" in refuse(data)

    def test_missing_class_declaration(self) -> None:
        data = example_dict()
        del data["device_classes"]["shared"]
        assert "missing: shared" in refuse(data)

    def test_wrong_version(self) -> None:
        data = example_dict()
        data["version"] = 2
        assert "version" in refuse(data)

    @pytest.mark.parametrize("text", ["", "- a list\n", "just text\n"])
    def test_top_level_must_be_a_mapping(self, text: str) -> None:
        with pytest.raises(PolicyError, match="mapping"):
            parse_policy(text)

    def test_reason_never_echoes_raw_values(self) -> None:
        data = example_dict()
        data["checks"]["encryption"]["freshness_days"] = "SECRET-LOOKING-VALUE"
        assert "SECRET-LOOKING-VALUE" not in refuse(data)


class TestReviewFindingsPolicy:
    """Regression tests for review findings D, E, F (2026-12-15)."""

    def test_d_deep_nesting_is_refused_cleanly(self) -> None:
        text = "version: " + "[" * 20000 + "]" * 20000
        assert len(text.encode()) < MAX_POLICY_BYTES
        with pytest.raises(PolicyError, match="nests too deeply"):
            parse_policy(text)

    def test_e_long_key_is_not_echoed(self) -> None:
        data = example_dict()
        data["A" * 5000] = 1
        reason = refuse(data)
        assert "AAAA" not in reason and "<key>" in reason and len(reason) <= 1000

    def test_e_non_printable_key_is_not_echoed(self) -> None:
        data = example_dict()
        data["evil​key"] = 1
        reason = refuse(data)
        assert "​" not in reason and "<key>" in reason

    def test_e_reason_is_capped(self) -> None:
        data = example_dict()
        for i in range(300):
            data[f"unknown_key_{i}"] = i
        assert len(refuse(data)) <= 1000

    @pytest.mark.parametrize(
        ("path", "value"),
        [
            (("checks", "encryption", "freshness_days"), True),
            (("checks", "encryption", "freshness_days"), "30"),
            (("checks", "os_patching", "unsupported_os_fails"), "no"),
            (("checks", "os_patching", "zero_day_cvss"), "9.0"),
            (("version",), True),
        ],
    )
    def test_f_wrong_types_are_refused(self, path: tuple[str, ...], value: object) -> None:
        data = example_dict()
        target = data
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        assert path[-1] in refuse(data)

    def test_f_integer_cvss_is_still_accepted(self) -> None:
        data = example_dict()
        data["checks"]["os_patching"]["zero_day_cvss"] = 9
        assert parse_policy(yaml.safe_dump(data)).os_patching.zero_day_cvss == 9
