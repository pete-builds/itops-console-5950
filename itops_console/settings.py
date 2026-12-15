"""Settings from the environment and .env, validated at startup (C26; S1 to S5)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Final

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError, field_validator

DEFAULT_MODEL: Final = "claude-opus-5-5"

# Variable name -> field name. Only these are read; nothing else is exported.
VARIABLES: Final[Mapping[str, str]] = {
    "LLM_BASE_URL": "llm_base_url",
    "LLM_API_KEY": "llm_api_key",
    "LLM_MODEL": "llm_model",
    "LLM_TIMEOUT_SECS": "llm_timeout_secs",
    "AGENT_MAX_STEPS": "agent_max_steps",
    "AGENT_MAX_TOKENS": "agent_max_tokens",
    "BASELINE_POLICY_PATH": "baseline_policy_path",
    "TRANSCRIPT_DIR": "transcript_dir",
    "LOG_DIR": "log_dir",
}
_FIELD_TO_VAR: Final = {v: k for k, v in VARIABLES.items()}


class SettingsError(ValueError):
    """Settings are invalid; ``problems`` names each variable and rule, never a value."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class Settings(BaseModel):
    """Validated settings. A missing API key means scoring-only mode (S3)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str = DEFAULT_MODEL
    llm_timeout_secs: int = 60
    agent_max_steps: int = 15
    agent_max_tokens: int = 60_000
    baseline_policy_path: Path = Path("policy/baseline.example.yaml")
    transcript_dir: Path = Path("transcripts")
    log_dir: Path = Path("logs")

    @field_validator("llm_base_url")
    @classmethod
    def _https_only(cls, v: str | None) -> str | None:
        if v is not None and (not v.startswith("https://") or len(v) > 300):
            raise ValueError("must be an https:// URL of at most 300 characters")
        return v

    @field_validator("llm_model")
    @classmethod
    def _model_name(cls, v: str) -> str:
        if not 1 <= len(v) <= 100:
            raise ValueError("must be 1 to 100 characters")
        return v

    @field_validator("llm_timeout_secs")
    @classmethod
    def _timeout(cls, v: int) -> int:
        if not 1 <= v <= 600:
            raise ValueError("must be 1 to 600")
        return v

    @field_validator("agent_max_steps")
    @classmethod
    def _steps(cls, v: int) -> int:
        if not 1 <= v <= 50:
            raise ValueError("must be 1 to 50")
        return v

    @field_validator("agent_max_tokens")
    @classmethod
    def _tokens(cls, v: int) -> int:
        if not 1_000 <= v <= 500_000:
            raise ValueError("must be 1000 to 500000")
        return v

    @property
    def model_enabled(self) -> bool:
        """True when a gateway key is configured; otherwise scoring-only mode."""
        return self.llm_api_key is not None


def load_settings(environ: Mapping[str, str], env_file: Path | None) -> Settings:
    """Read the environment and .env; raise SettingsError naming each problem."""
    file_values: dict[str, str | None] = {}
    if env_file is not None and env_file.is_file():
        file_values = dict(dotenv_values(env_file))
    raw: dict[str, str] = {}
    for var, field in VARIABLES.items():
        value = environ.get(var, file_values.get(var))
        if value is not None and value.strip() != "":
            raw[field] = value.strip()
    problems: list[str] = []
    settings: Settings | None = None
    try:
        settings = Settings.model_validate(raw)
    except ValidationError as exc:
        for item in exc.errors(include_input=False, include_url=False):
            field = str(item["loc"][0]) if item["loc"] else "?"
            var = _FIELD_TO_VAR.get(field, field)
            problems.append(f"{var}: {item['msg']}")
    # Cross-checks run on the raw values, so they are reported with any field errors (S2).
    if "llm_api_key" in raw and "llm_base_url" not in raw:
        problems.append("LLM_BASE_URL: required when LLM_API_KEY is set")
    policy_path = Path(raw.get("baseline_policy_path", str(Settings().baseline_policy_path)))
    if not policy_path.is_file():
        problems.append("BASELINE_POLICY_PATH: file not found")
    if problems or settings is None:
        raise SettingsError(problems)
    return settings


def secret_values(settings: Settings) -> list[str]:
    """Every secret's value, for the redactors only (S5)."""
    if settings.llm_api_key is None:
        return []
    value = settings.llm_api_key.get_secret_value()
    return [value] if value else []
