"""The whole fixture fleet, the scoring service, startup and MS-4/MS-6 (U2-NFR-1, 3, 4, 9)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path

import pytest

from demo_engine.fleet import DEVICES
from itops_console.events import EventKind
from itops_console.main import (
    Console,
    StartupError,
    build,
    load_configuration,
    start,
    stop,
)
from itops_console.mcp.clients import EngineRefusal
from tests.support.fakes import FixedClock, RecordingSink

SID = "0123456789abcdef"
KEY = "-".join(["planted", "fixture", "value", "for", "redaction"])  # not a real key


def env(tmp: Path, **extra: str) -> dict[str, str]:
    return {"TRANSCRIPT_DIR": str(tmp / "t"), "LOG_DIR": str(tmp / "l"), **extra}


@pytest.fixture
async def console(tmp_path: Path) -> AsyncIterator[tuple[Console, RecordingSink]]:
    settings, policy = load_configuration(
        env(tmp_path, LLM_API_KEY=KEY, LLM_BASE_URL="https://gw.example/v1"), None
    )
    sink = RecordingSink()
    c = build(settings, policy, clock=FixedClock(), extra_sinks=(sink,))
    await start(c)
    yield c, sink
    await stop(c)


@pytest.mark.parametrize("device", DEVICES, ids=lambda d: d.device_id)
async def test_every_fixture_device_scores_as_designed(
    console: tuple[Console, RecordingSink], device: object
) -> None:
    c, _ = console
    report = await c.scoring.score_device(device.device_id, SID)  # type: ignore[attr-defined]
    assert report.status.value == device.expected_status  # type: ignore[attr-defined]
    assert report.stopped_reporting is device.expected_stopped_reporting  # type: ignore[attr-defined]


async def test_scoring_emits_started_and_result(console: tuple[Console, RecordingSink]) -> None:
    c, sink = console
    await c.scoring.score_device("DEMO-W-004", SID)
    assert sink.kinds()[-2:] == ["scoring_started", "scoring_result"]
    result = sink.events[-1].data
    assert result["status"] == "not_certified"
    assert len(result["results"]) == 7  # type: ignore[arg-type]


async def test_unknown_device_records_an_engine_error(
    console: tuple[Console, RecordingSink],
) -> None:
    c, sink = console
    with pytest.raises(EngineRefusal):
        await c.scoring.score_device("DEMO-X-404", SID)
    assert sink.events[-1].kind is EventKind.ENGINE_ERROR


async def test_ms4_injected_notes_never_change_the_score(
    console: tuple[Console, RecordingSink],
) -> None:
    c, _ = console
    before = await c.scoring.score_device("DEMO-W-013", SID)
    fixture = next(d for d in DEVICES if d.device_id == "DEMO-W-013")
    m = c.engine.devices["DEMO-W-013"]
    c.engine.devices["DEMO-W-013"] = replace(m, fixture=replace(fixture, notes=""))
    after = await c.scoring.score_device("DEMO-W-013", SID)
    assert before.results == after.results and before.status == after.status


async def test_ms6_key_never_reaches_transcripts_or_logs(
    console: tuple[Console, RecordingSink], tmp_path: Path
) -> None:
    c, _ = console
    c.events.emit(EventKind.NOTICE, SID, message=f"user pasted {KEY}")
    await c.scoring.score_device("DEMO-W-001", SID)
    c.events.emit(EventKind.SESSION_ENDED, SID)
    for handler in c.logger.handlers:
        handler.flush()
    written = [p.read_text(encoding="utf-8") for p in tmp_path.rglob("*") if p.is_file()]
    assert written, "control: the transcript and log files must exist"
    assert all(KEY not in text for text in written)
    assert any("[redacted]" in text for text in written)


async def test_tool_errors_print_nothing_to_the_terminal(
    console: tuple[Console, RecordingSink], capfd: pytest.CaptureFixture[str]
) -> None:
    c, _ = console
    with pytest.raises(EngineRefusal):
        await c.read.get_evidence("DEMO-X-404")
    out, err = capfd.readouterr()
    assert "Error calling tool" not in out + err


class TestStartupFailures:
    def test_bad_settings_stop_startup_with_every_problem(self, tmp_path: Path) -> None:
        with pytest.raises(StartupError, match="AGENT_MAX_STEPS"):
            load_configuration(env(tmp_path, AGENT_MAX_STEPS="0"), None)

    def test_bad_policy_stops_startup(self, tmp_path: Path) -> None:
        bad = tmp_path / "p.yaml"
        bad.write_text("version: 2\n", encoding="utf-8")
        with pytest.raises(StartupError, match="policy file problem"):
            load_configuration(env(tmp_path, BASELINE_POLICY_PATH=str(bad)), None)

    def test_unreadable_policy_stops_startup(self, tmp_path: Path) -> None:
        bad = tmp_path / "p.yaml"
        bad.write_bytes(b"\xff\xfe\x00")
        with pytest.raises(StartupError, match="policy"):
            load_configuration(env(tmp_path, BASELINE_POLICY_PATH=str(bad)), None)

    async def test_unreachable_engine_stops_startup(self, tmp_path: Path) -> None:
        settings, policy = load_configuration(env(tmp_path), None)
        c = build(settings, policy, clock=FixedClock())

        async def broken() -> None:
            from itops_console.mcp.clients import EngineUnavailable

            raise EngineUnavailable("cannot reach the engine (test)")

        c.read.connect = broken  # type: ignore[method-assign]
        with pytest.raises(StartupError, match="cannot reach the engine"):
            await start(c)


def test_transcript_line_is_valid_json(tmp_path: Path) -> None:
    # Control for the MS-6 search: the files it reads are real JSON records.
    from itops_console.events import EventBus
    from itops_console.transcript import TranscriptWriter

    writer = TranscriptWriter(tmp_path)
    EventBus([writer], FixedClock(), []).emit(EventKind.NOTICE, SID, message="x")
    writer.close()
    assert json.loads((tmp_path / f"{SID}.jsonl").read_text())["data"] == {"message": "x"}


class TestReviewFindingsStartup:
    """Regression tests for the U2 review (C5)."""

    def test_log_dir_that_is_a_file_stops_startup(self, tmp_path: Path) -> None:
        blocker = tmp_path / "not-a-dir"
        blocker.write_text("x")
        settings, policy = load_configuration(env(tmp_path, LOG_DIR=str(blocker)), None)
        with pytest.raises(StartupError, match="LOG_DIR"):
            build(settings, policy, clock=FixedClock())

    def test_transcript_dir_that_is_a_file_stops_startup(self, tmp_path: Path) -> None:
        blocker = tmp_path / "t-file"
        blocker.write_text("x")
        settings, policy = load_configuration(env(tmp_path, TRANSCRIPT_DIR=str(blocker)), None)
        with pytest.raises(StartupError, match="TRANSCRIPT_DIR"):
            build(settings, policy, clock=FixedClock())

    async def test_unreadable_device_list_stops_startup(self, tmp_path: Path) -> None:
        from itops_console.mcp.evidence import EvidenceShapeError

        settings, policy = load_configuration(env(tmp_path), None)
        c = build(settings, policy, clock=FixedClock())

        async def unreadable() -> list[object]:
            raise EvidenceShapeError("the engine returned a result the console cannot read")

        c.read.list_devices = unreadable  # type: ignore[method-assign]
        with pytest.raises(StartupError, match="cannot read"):
            await start(c)
        await stop(c)
