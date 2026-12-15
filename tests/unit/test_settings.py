"""Settings (S1 to S5; US-5.1, US-5.6, MS-6)."""

from __future__ import annotations

from pathlib import Path

import pytest

from itops_console.settings import SettingsError, load_settings, secret_values

KEY = "-".join(["planted", "settings", "value"])  # not a real key


def test_defaults_without_a_key_mean_scoring_only() -> None:
    s = load_settings({}, None)
    assert s.model_enabled is False
    assert s.llm_model == "claude-opus-5-5"
    assert secret_values(s) == []


def test_key_and_https_url_enable_the_model() -> None:
    s = load_settings({"LLM_API_KEY": KEY, "LLM_BASE_URL": "https://gw.example/v1"}, None)
    assert s.model_enabled and secret_values(s) == [KEY]


def test_env_file_is_read_and_environment_wins(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("LLM_MODEL=from-file\nAGENT_MAX_STEPS=7\n", encoding="utf-8")
    s = load_settings({"LLM_MODEL": "from-env"}, env)
    assert s.llm_model == "from-env" and s.agent_max_steps == 7


def test_missing_env_file_is_fine(tmp_path: Path) -> None:
    assert load_settings({}, tmp_path / "absent.env").agent_max_steps == 15


def test_every_problem_is_named_and_no_value_is_echoed() -> None:
    with pytest.raises(SettingsError) as info:
        load_settings(
            {
                "LLM_BASE_URL": "http://insecure.example/" + KEY,
                "AGENT_MAX_STEPS": "0",
                "LLM_TIMEOUT_SECS": "999",
            },
            None,
        )
    text = " ".join(info.value.problems)
    assert "LLM_BASE_URL" in text and "AGENT_MAX_STEPS" in text and "LLM_TIMEOUT_SECS" in text
    assert KEY not in text


@pytest.mark.parametrize(
    ("var", "value"),
    [("AGENT_MAX_TOKENS", "10"), ("LLM_MODEL", "x" * 101), ("AGENT_MAX_STEPS", "many")],
)
def test_out_of_range_values_are_refused(var: str, value: str) -> None:
    with pytest.raises(SettingsError, match=var):
        load_settings({var: value}, None)


def test_key_without_base_url_is_refused() -> None:
    with pytest.raises(SettingsError, match="LLM_BASE_URL"):
        load_settings({"LLM_API_KEY": KEY}, None)


def test_missing_policy_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SettingsError, match="BASELINE_POLICY_PATH"):
        load_settings({"BASELINE_POLICY_PATH": str(tmp_path / "nope.yaml")}, None)


def test_blank_values_count_as_unset() -> None:
    assert load_settings({"LLM_API_KEY": "  ", "LLM_BASE_URL": ""}, None).model_enabled is False


def test_env_example_lists_every_variable_with_no_secret() -> None:
    from itops_console.settings import VARIABLES

    text = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")
    for var in VARIABLES:
        assert f"\n{var}=" in text
    assert "\nLLM_API_KEY=\n" in text


def test_s2_field_errors_and_cross_checks_are_reported_together(tmp_path: Path) -> None:
    """Review finding (S2): every problem in one error, not just the first kind."""
    with pytest.raises(SettingsError) as info:
        load_settings(
            {
                "AGENT_MAX_STEPS": "0",
                "LLM_API_KEY": KEY,
                "BASELINE_POLICY_PATH": str(tmp_path / "missing.yaml"),
            },
            None,
        )
    names = [p.split(":")[0] for p in info.value.problems]
    assert names == ["AGENT_MAX_STEPS", "LLM_BASE_URL", "BASELINE_POLICY_PATH"]
