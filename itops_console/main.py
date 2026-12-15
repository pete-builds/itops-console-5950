"""Composition root: build every shared component once and start them (C30; C5, B6).

Startup is fail-closed: settings, then the policy, then the bundled demo
engine, the read client and one device list. The first failure stops startup
with its reason (Q11). U3 adds the terminal chat, the agent and the console
script entry point.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from demo_engine.server import DemoEngine, create_server
from itops_console.baseline.models import Policy
from itops_console.baseline.policy import PolicyError, parse_policy
from itops_console.events import Clock, EventBus, EventSink
from itops_console.files import ensure_private_dir
from itops_console.logs import LogSink, configure_logging
from itops_console.mcp.clients import DeviceSummary, EngineError, ReadClient
from itops_console.mcp.evidence import EvidenceShapeError
from itops_console.scoring import ScoringService
from itops_console.settings import Settings, SettingsError, load_settings, secret_values
from itops_console.transcript import TranscriptWriter


class StartupError(Exception):
    """Startup stopped; ``reason`` says why in plain words, without secret values."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def utc_now() -> datetime:
    """The real clock. Only the composition root uses it (NFR design Q3)."""
    return datetime.now(UTC)


@dataclass
class Console:
    """Every shared component, created once (B6)."""

    settings: Settings
    policy: Policy
    engine: DemoEngine
    read: ReadClient
    events: EventBus
    transcripts: TranscriptWriter
    scoring: ScoringService
    logger: logging.Logger


def load_configuration(
    environ: Mapping[str, str], env_file: Path | None
) -> tuple[Settings, Policy]:
    """Settings and policy, or StartupError naming every problem (S2, FR-POL-1)."""
    try:
        settings = load_settings(environ, env_file)
    except SettingsError as exc:
        raise StartupError("settings problem: " + "; ".join(exc.problems)) from None
    try:
        policy = parse_policy(settings.baseline_policy_path.read_text(encoding="utf-8"))
    except PolicyError as exc:
        raise StartupError(f"policy file problem: {exc.reason}") from None
    except UnicodeDecodeError:
        raise StartupError("policy file problem: not UTF-8 text") from None
    except OSError as exc:
        raise StartupError(f"cannot read the policy file ({type(exc).__name__})") from None
    return settings, policy


def build(
    settings: Settings,
    policy: Policy,
    *,
    clock: Clock,
    extra_sinks: tuple[EventSink, ...] = (),
) -> Console:
    """Create every component once and wire them explicitly; StartupError if a directory fails."""
    secrets = secret_values(settings)
    try:
        logger = configure_logging(settings.log_dir, secrets)
    except OSError as exc:
        raise StartupError(f"cannot use LOG_DIR ({type(exc).__name__})") from None
    try:
        ensure_private_dir(settings.transcript_dir)
    except OSError as exc:
        raise StartupError(f"cannot use TRANSCRIPT_DIR ({type(exc).__name__})") from None
    engine = DemoEngine(start=clock(), clock=clock)
    read = ReadClient(create_server(engine))
    transcripts = TranscriptWriter(settings.transcript_dir)
    events = EventBus([transcripts, LogSink(logger), *extra_sinks], clock, secrets)
    scoring = ScoringService(read, policy, clock, events)
    return Console(settings, policy, engine, read, events, transcripts, scoring, logger)


async def start(console: Console) -> list[DeviceSummary]:
    """Connect to the engine and list devices once; StartupError if it cannot (Q11)."""
    try:
        await console.read.connect()
        return await console.read.list_devices()
    except (EngineError, EvidenceShapeError) as exc:
        raise StartupError(f"cannot reach the engine: {exc}") from None


async def stop(console: Console) -> None:
    """Close the engine session and every transcript file."""
    await console.read.close()
    console.transcripts.close()
