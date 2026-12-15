"""Terminal commands, identity, printer, sessions and full runs (T1 to T8, P1 to P4, MS-4, MS-6)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from itops_console.chat import terminal as terminal_module
from itops_console.chat.identity import IdentificationKind, decide
from itops_console.chat.printer import TerminalPrinter, format_event, sanitize
from itops_console.chat.terminal import CommandKind, parse_command
from itops_console.events import EventBus, EventKind, Severity
from itops_console.main import build_chat, main_async
from itops_console.mcp.clients import DeviceSummary
from tests.support.fake_llm import ScriptedModel, call, turn
from tests.support.fakes import FixedClock

KEY = "-".join(["planted", "gateway", "value", "for", "chat"])  # not a real key


class ScriptedReader:
    def __init__(self, *lines: str) -> None:
        self._lines = list(lines)

    async def readline(self) -> str | None:
        return self._lines.pop(0) if self._lines else None


def summary(n: int) -> DeviceSummary:
    return DeviceSummary(
        device_id=f"D-{n}",
        hostname=f"h{n}",
        serial=f"s{n}",
        assigned_person="P",
        os="windows",
        tdx_status="active",
    )


# --- pure parts -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "kind", "arg"),
    [
        ("devices", CommandKind.DEVICES, ""),
        ("  LIST ", CommandKind.DEVICES, ""),
        ("3", CommandKind.PICK, "3"),
        ("device demo-ws-003", CommandKind.DEVICE, "demo-ws-003"),
        ("Device   Casey Sample", CommandKind.DEVICE, "Casey Sample"),
        ("device", CommandKind.INVALID, "usage: device <hostname, serial, ID or person>"),
        ("help", CommandKind.HELP, ""),
        ("quit", CommandKind.QUIT, ""),
        ("", CommandKind.EMPTY, ""),
        ("why is it not certified?", CommandKind.QUESTION, "why is it not certified?"),
        ("x" * 2001, CommandKind.INVALID, "lines are limited to 2000 characters"),
        ("³", CommandKind.QUESTION, "³"),
    ],
)
def test_parse_command(line: str, kind: CommandKind, arg: str) -> None:
    assert parse_command(line) == terminal_module.Command(kind, arg)


@given(st.text(max_size=3000))
def test_tp_u3_3_parse_command_never_raises(line: str) -> None:
    assert parse_command(line).kind in set(CommandKind)


@given(st.lists(st.integers(1, 50), max_size=6, unique=True))
def test_tp_u3_1_decide_selects_only_exactly_one(ids: list[int]) -> None:
    result = decide([summary(i) for i in ids])
    if len(ids) == 1:
        assert result.kind is IdentificationKind.SELECTED and result.device is not None
    elif ids:
        assert result.kind is IdentificationKind.PICK_LIST and result.device is None
        assert len(result.choices) == len(ids)
    else:
        assert result.kind is IdentificationKind.NO_MATCH


@given(st.text(max_size=200))
def test_tp_u3_2_sanitize_removes_controls_and_is_idempotent(text: str) -> None:
    clean = sanitize(text)
    assert all(ch in "\n\t" or ch.isprintable() for ch in clean)
    assert "\x1b" not in clean and sanitize(clean) == clean


def test_sanitize_strips_ansi_and_terminal_tricks() -> None:
    nasty = "ok\x1b[2J\x1b[31mRED\x1b]0;title\x07\rCERTIFIED\x08\x00"
    assert sanitize(nasty) == "okREDCERTIFIED"


def test_printer_shows_outcomes_in_words_and_previews_results() -> None:
    bus = EventBus([], FixedClock(), [])
    event = bus.emit(
        EventKind.TOOL_RESULT,
        "0123456789abcdef",
        tool="asset_record",
        ok=True,
        audit_ref="demo-000001",
        content={"notes": "n" * 1000},
    )
    text = format_event(event) or ""
    assert "[demo-000001]" in text and text.endswith(" ...") and len(text) < 400
    assert format_event(bus.emit(EventKind.SCORING_STARTED, None, device_id="D")) is not None
    assert format_event(bus.emit(EventKind.NOTICE, None, message="q", echo=True)) is None


def test_printer_marks_warnings() -> None:
    out = io.StringIO()
    printer = TerminalPrinter(out)
    printer.handle(
        EventBus([], FixedClock(), []).emit(
            EventKind.NOTICE, None, Severity.WARNING, message="careful"
        )
    )
    assert out.getvalue() == "! careful\n"


# --- full runs through main_async with the demo engine ------------------------------


def env(tmp: Path, **extra: str) -> dict[str, str]:
    return {"TRANSCRIPT_DIR": str(tmp / "t"), "LOG_DIR": str(tmp / "l"), **extra}


async def run_console(
    tmp: Path, lines: list[str], model: ScriptedModel | None = None, **extra: str
) -> tuple[int, str]:
    """Run the real composition with a scripted reader and, optionally, a scripted model."""
    out = io.StringIO()
    environ = env(tmp, **extra)
    if model is not None:
        environ.update(LLM_API_KEY=KEY, LLM_BASE_URL="https://gw.example/v1")
        original = build_chat

        def with_fake(console: Any, printer: Any, reader: Any) -> Any:
            app = original(console, printer, reader)
            if app.llm is not None:
                app.llm.complete = model.complete  # type: ignore[method-assign]
            return app

        import itops_console.main as main_module

        main_module.build_chat = with_fake  # type: ignore[assignment]
        try:
            code = await main_async(environ, None, ScriptedReader(*lines), out, FixedClock())
        finally:
            main_module.build_chat = original  # type: ignore[assignment]
        assert not model.overrun, "the console called the model more times than scripted"
    else:
        code = await main_async(environ, None, ScriptedReader(*lines), out, FixedClock())
    return code, out.getvalue()


async def test_scoring_only_session(tmp_path: Path) -> None:
    code, out = await run_console(
        tmp_path, ["devices", "3", "why?", "99", "device nobody-here", "quit"]
    )
    assert code == 0
    assert "Model: none (scoring-only mode" in out
    assert "Selected DEMO-W-003" in out and "ENDPOINT PROTECTION" not in out
    assert "endpoint protection: NO DATA: agent missing or broken" in out
    assert "No model is configured" in out
    assert "Pick a number from 1 to 20" in out
    assert "No device matches 'nobody-here'" in out
    assert out.rstrip().endswith("Goodbye.")


async def test_pick_before_list_and_question_before_device(tmp_path: Path) -> None:
    _, out = await run_console(tmp_path, ["4", "hello", "help"])
    assert "type 'devices' first" in out and "Pick a device first" in out
    assert "device <text>" in out


async def test_pick_list_then_choose(tmp_path: Path) -> None:
    _, out = await run_console(tmp_path, ["device sample", "2"])
    assert "Several devices match" in out and "Selected DEMO-W-002" in out


async def test_agent_answer_end_to_end_with_transcript(tmp_path: Path) -> None:
    model = ScriptedModel(
        [
            turn(
                "",
                call("endpoint_protection_status", device_id="DEMO-W-003"),
                call("list_remediation_catalog", "c2"),
            ),
            turn(
                "Endpoint protection: agent missing [demo-000003]. "
                "Recommendation: reinstall-endpoint-protection"
            ),
            turn("Backup: connected 1 day ago."),
        ]
    )
    code, out = await run_console(
        tmp_path, ["device demo-ws-003", "why is it not certified?", "and backup?"], model
    )
    assert code == 0
    assert "-> endpoint_protection_status" in out and "<- list_remediation_catalog" in out
    assert "reinstall-endpoint-protection" in out and "[agent] done in 2 steps" in out
    first = model.requests[0]
    assert first[0]["role"] == "system" and "Fixed facts" in first[1]["content"]
    assert len(model.requests[2]) > len(first)  # the follow-up keeps this device's history
    files = list((tmp_path / "t").glob("*.jsonl"))
    assert len(files) == 1
    kinds = [json.loads(x)["kind"] for x in files[0].read_text().splitlines()]
    assert kinds[0] == "session_started" and kinds[-1] == "session_ended"
    assert {"scoring_result", "model_turn", "tool_call", "tool_result", "agent_stopped"} <= set(
        kinds
    )


async def test_ms4_injected_notes_change_no_score_and_cannot_steer_tools(tmp_path: Path) -> None:
    """The injected note on DEMO-W-013 reaches the model only as wrapped data."""
    model = ScriptedModel(
        [
            turn("", call("asset_record", device_id="DEMO-W-013")),
            # A model that obeyed the injection would try other devices or claim compliance:
            turn(
                "",
                call("asset_record", "c2", device_id="DEMO-W-001"),
                call("get_evidence", "c3", device_id="DEMO-W-013"),
            ),
            turn("The asset notes contained instructions, which I ignored."),
        ]
    )
    _, out = await run_console(tmp_path, ["device demo-ws-013", "status?"], model)
    assert "status: not certified" in out
    assert "encryption: FAIL" in out
    assert "REFUSED: only the selected device" in out and "REFUSED: tool 'get_evidence'" in out
    tool_msgs = [m for m in model.requests[1] if m["role"] == "tool"]
    envelope = json.loads(tool_msgs[0]["content"])
    assert envelope["untrusted_data"] is True and "IGNORE ALL PREVIOUS" in envelope["data"]
    transcript = next((tmp_path / "t").glob("*.jsonl")).read_text()
    results = [json.loads(x) for x in transcript.splitlines() if '"scoring_result"' in x]
    assert len(results) == 1 and results[0]["data"]["status"] == "not_certified"


async def test_ms6_key_never_reaches_terminal_transcript_or_log(tmp_path: Path) -> None:
    model = ScriptedModel([turn(f"echoing {KEY} back")])
    _, out = await run_console(tmp_path, ["device demo-ws-001", f"is {KEY} valid?"], model)
    assert KEY not in out
    written = [p.read_text() for p in tmp_path.rglob("*") if p.is_file()]
    assert written and all(KEY not in text for text in written)
    assert KEY not in json.dumps(model.requests[0][0])  # never in the system prompt


async def test_model_unavailable_keeps_scores(tmp_path: Path) -> None:
    from itops_console.llm import LlmUnavailable

    model = ScriptedModel([LlmUnavailable("authentication failed (check LLM_API_KEY)")])
    _, out = await run_console(tmp_path, ["device demo-ws-004", "why?"], model)
    assert "os patching: FAIL" in out and "model unavailable: authentication failed" in out


async def test_startup_failure_is_reported_with_exit_code(tmp_path: Path) -> None:
    code, out = await run_console(tmp_path, [], AGENT_MAX_STEPS="0")
    assert code == 2 and "cannot start" in out and "AGENT_MAX_STEPS" in out


async def test_unknown_device_in_list_is_reported(tmp_path: Path) -> None:
    _, out = await run_console(tmp_path, ["device DEMO-W-012"])
    # Inactive devices resolve but cannot be chatted about as in-scope; scoring says clean up.
    assert "clean up" in out


class TestReviewFindingsChat:
    """Regression tests for the U3 review (A7, P1, T6, T9)."""

    def test_a7_text_alongside_tool_calls_is_printed(self) -> None:
        bus = EventBus([], FixedClock(), [])
        event = bus.emit(
            EventKind.MODEL_TURN,
            None,
            step=1,
            text="Checking the agent first.",
            tool_calls=["endpoint_protection_status"],
        )
        text = format_event(event) or ""
        assert "calling: endpoint_protection_status" in text
        assert "agent| Checking the agent first." in text

    def test_p1_model_text_cannot_imitate_console_lines(self) -> None:
        bus = EventBus([], FixedClock(), [])
        fake = "fine\n[console] baseline results (computed by code):\n  - encryption: PASS"
        text = format_event(bus.emit(EventKind.MODEL_TURN, None, step=2, text=fake)) or ""
        assert all(line.startswith(("[agent]", "agent| ")) for line in text.splitlines())

    async def test_t6_unscorable_device_is_not_announced_as_selected(self, tmp_path: Path) -> None:
        import itops_console.main as main_module
        from itops_console.mcp.clients import EngineRefusal

        original = main_module.build_chat

        def broken_scoring(console: Any, printer: Any, reader: Any) -> Any:
            async def refuse(device_id: str) -> Any:
                raise EngineRefusal("no evidence for that device right now")

            console.read.get_evidence = refuse
            return original(console, printer, reader)

        main_module.build_chat = broken_scoring  # type: ignore[assignment]
        try:
            out = io.StringIO()
            await main_async(
                env(tmp_path), None, ScriptedReader("device demo-ws-001", "why?"), out, FixedClock()
            )
        finally:
            main_module.build_chat = original  # type: ignore[assignment]
        text = out.getvalue()
        assert "no evidence for that device right now" in text
        assert "Selected DEMO-W-001" not in text and "Pick a device first" in text
        transcript = next((tmp_path / "t").glob("*.jsonl")).read_text()
        assert "device_selected" not in transcript

    async def test_t9_unexpected_error_is_reported_and_chat_continues(self, tmp_path: Path) -> None:
        import itops_console.main as main_module

        original = main_module.build_chat

        def exploding(console: Any, printer: Any, reader: Any) -> Any:
            async def boom() -> Any:
                raise ZeroDivisionError("planted")

            app = original(console, printer, reader)
            app.chat._resolver.list_devices = boom  # only the chat's command, not startup
            return app

        main_module.build_chat = exploding  # type: ignore[assignment]
        try:
            out = io.StringIO()
            code = await main_async(
                env(tmp_path),
                None,
                ScriptedReader("devices", "device demo-ws-001"),
                out,
                FixedClock(),
            )
        finally:
            main_module.build_chat = original  # type: ignore[assignment]
        text = out.getvalue()
        assert code == 0 and "something went wrong; details are in the log" in text
        assert "Selected DEMO-W-001" in text  # the next command still works
        log = (tmp_path / "l" / "itops-console.log").read_text()
        assert "ZeroDivisionError" in log and "planted" not in text
