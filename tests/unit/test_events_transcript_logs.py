"""Events, transcripts and logs (E1 to E6; US-4.2, MS-6; TP-U2-1, TP-U2-2)."""

from __future__ import annotations

import json
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from itops_console.events import REDACTED, EventBus, EventKind, Severity, redact
from itops_console.logs import LogSink, configure_logging
from itops_console.transcript import TranscriptRecord, TranscriptWriter, from_line, to_line
from tests.support.fakes import FailingSink, FixedClock, RecordingSink

SID = "0123456789abcdef"
SECRET = "-".join(["planted", "value", "for", "redaction"])  # not a real key


class TestBus:
    def test_sinks_receive_events_in_order_with_redaction(self) -> None:
        first, second = RecordingSink(), RecordingSink()
        bus = EventBus([first, second], FixedClock(), [SECRET])
        bus.emit(EventKind.NOTICE, SID, message=f"key is {SECRET}", nested={"k": [SECRET]})
        assert first.events == second.events
        data = first.events[0].data
        assert data["message"] == f"key is {REDACTED}"
        assert SECRET not in json.dumps(data)

    def test_failing_sink_does_not_stop_others_and_reports_once(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        good = RecordingSink()
        bus = EventBus([FailingSink(), good], FixedClock(), [])
        with caplog.at_level("ERROR", logger="itops_console"):
            bus.emit(EventKind.NOTICE, SID)
            bus.emit(EventKind.NOTICE, SID)
        assert len(good.events) == 2
        failures = [r for r in caplog.records if "record sink" in r.getMessage()]
        assert len(failures) == 1 and failures[0].levelname == "ERROR"

    def test_add_sink(self) -> None:
        bus = EventBus([], FixedClock(), [])
        sink = RecordingSink()
        bus.add_sink(sink)
        bus.emit(EventKind.NOTICE, None, severity=Severity.WARNING)
        assert sink.events[0].severity is Severity.WARNING


json_text = st.text(max_size=30)
json_values = st.recursive(
    st.none() | st.booleans() | st.integers(-1000, 1000) | json_text,
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(json_text, inner, max_size=3),
    max_leaves=10,
)


@given(
    st.text(min_size=8, max_size=40).filter(
        lambda s: s.strip() == s and len(set(s)) > 3 and s not in REDACTED
    ),
    json_values,
)
def test_tp_u2_2_no_sink_ever_sees_the_secret(secret: str, value: object) -> None:
    sink = RecordingSink()
    bus = EventBus([sink], FixedClock(), [secret])
    bus.emit(EventKind.NOTICE, SID, payload=value, leak=f"x{secret}y")  # type: ignore[arg-type]
    assert secret not in json.dumps(sink.events[0].data, ensure_ascii=False)


def test_redact_leaves_other_values_alone() -> None:
    assert redact({"n": 3, "b": True, "x": None}, ["s3cret"]) == {"n": 3, "b": True, "x": None}


records = st.builds(
    TranscriptRecord,
    seq=st.integers(1, 10_000),
    at=st.datetimes(timezones=st.just(UTC)),
    session_id=st.just(SID),
    kind=st.sampled_from(EventKind),
    severity=st.sampled_from(Severity),
    data=st.dictionaries(json_text, json_values, max_size=4),
)


@given(records)
def test_tp_u2_1_transcript_round_trip(record: TranscriptRecord) -> None:
    assert from_line(to_line(record)) == record


class TestTranscriptWriter:
    def test_one_append_only_file_per_session_with_private_permissions(
        self, tmp_path: Path
    ) -> None:
        directory = tmp_path / "t"
        writer = TranscriptWriter(directory)
        bus = EventBus([writer], FixedClock(), [])
        bus.emit(EventKind.SESSION_STARTED, SID)
        bus.emit(EventKind.TOOL_CALL, SID, tool="asset_record")
        bus.emit(EventKind.NOTICE, None, message="startup only")
        bus.emit(EventKind.SESSION_ENDED, SID)
        path = directory / f"{SID}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        assert [from_line(x).seq for x in lines] == [1, 2, 3]
        assert [from_line(x).kind for x in lines][-1] is EventKind.SESSION_ENDED
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_reopened_session_appends_rather_than_rewrites(self, tmp_path: Path) -> None:
        for _ in range(2):
            writer = TranscriptWriter(tmp_path)
            EventBus([writer], FixedClock(), []).emit(EventKind.NOTICE, SID)
            writer.close()
        assert len((tmp_path / f"{SID}.jsonl").read_text().splitlines()) == 2

    @pytest.mark.parametrize("bad", ["../../etc/passwd", "ABCDEF" + "0123456789", "short"])
    def test_session_id_must_be_16_hex(self, tmp_path: Path, bad: str) -> None:
        with pytest.raises(ValueError, match="16 lowercase hex"):
            TranscriptWriter(tmp_path).path_for(bad)


class TestLogs:
    def test_json_lines_redacted_and_private(self, tmp_path: Path) -> None:
        logger = configure_logging(tmp_path / "logs", [SECRET])
        bus = EventBus([LogSink(logger)], FixedClock(), [])
        bus.emit(EventKind.ENGINE_ERROR, SID, Severity.WARNING, message=f"bad {SECRET}")
        logger.warning("direct %s", SECRET)
        for handler in logger.handlers:
            handler.flush()
        path = tmp_path / "logs" / "itops-console.log"
        lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
        assert lines[0]["kind"] == "engine_error" and lines[0]["session_id"] == SID
        assert lines[0]["level"] == "WARNING"
        assert SECRET not in path.read_text(encoding="utf-8")
        assert stat.S_IMODE((tmp_path / "logs").stat().st_mode) == 0o700
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_rotation_keeps_90_days(self, tmp_path: Path) -> None:
        logger = configure_logging(tmp_path, [])
        handler = logger.handlers[0]
        assert getattr(handler, "backupCount", None) == 90
        assert getattr(handler, "when", None) == "MIDNIGHT"


def test_clock_is_injected() -> None:
    clock = FixedClock(datetime(2030, 1, 1, tzinfo=UTC))
    sink = RecordingSink()
    EventBus([sink], clock, []).emit(EventKind.NOTICE, None)
    clock.now += timedelta(days=1)
    assert sink.events[0].at == datetime(2030, 1, 1, tzinfo=UTC)


class TestReviewFindingsRecords:
    """Regression tests for the U2 review (E6, L1, L2, L3)."""

    def test_e6_failing_sink_is_logged_at_error(self, tmp_path: Path) -> None:
        logger = configure_logging(tmp_path / "logs", [])
        bus = EventBus([FailingSink(), LogSink(logger)], FixedClock(), [])
        bus.emit(EventKind.NOTICE, SID)
        for handler in logger.handlers:
            handler.flush()
        lines = (tmp_path / "logs" / "itops-console.log").read_text().splitlines()
        errors = [json.loads(x) for x in lines if json.loads(x)["level"] == "ERROR"]
        assert errors and "FailingSink" in errors[0]["message"]

    def test_e6_failing_log_sink_goes_to_stderr(self, capsys: pytest.CaptureFixture[str]) -> None:
        class BrokenLogSink(FailingSink):
            is_log_sink = True

        EventBus([BrokenLogSink()], FixedClock(), []).emit(EventKind.NOTICE, SID)
        assert "BrokenLogSink" in capsys.readouterr().err

    def test_l1_rotated_log_file_is_private(self, tmp_path: Path) -> None:
        logger = configure_logging(tmp_path, [])
        handler = logger.handlers[0]
        logger.info("before")
        handler.doRollover()  # type: ignore[attr-defined]
        logger.info("after")
        path = tmp_path / "itops-console.log"
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert len(list(tmp_path.iterdir())) == 2  # rotated copy plus the new file

    def test_l1_existing_loose_log_file_is_tightened(self, tmp_path: Path) -> None:
        path = tmp_path / "itops-console.log"
        path.write_text("")
        path.chmod(0o644)
        configure_logging(tmp_path, [])
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_l2_existing_directory_keeps_its_permissions(self, tmp_path: Path) -> None:
        tmp_path.chmod(0o755)
        configure_logging(tmp_path, [])
        TranscriptWriter(tmp_path).handle(
            EventBus([], FixedClock(), []).emit(EventKind.NOTICE, SID)
        )
        assert stat.S_IMODE(tmp_path.stat().st_mode) == 0o755

    def test_l3_reconfiguring_closes_old_handlers(self, tmp_path: Path) -> None:
        first = configure_logging(tmp_path / "a", []).handlers[0]
        configure_logging(tmp_path / "b", [])
        assert first.stream is None or first.stream.closed  # type: ignore[attr-defined]
