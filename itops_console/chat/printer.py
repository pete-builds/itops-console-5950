"""The only writer to the terminal after startup (C20; P1 to P4, rule B7).

Every line is sanitized just before it is written: control characters and
escape sequences are removed, so device data cannot fake or hide output
(MS-4). Outcomes are written as words.
"""

from __future__ import annotations

import json
import re
from typing import Any, Final, TextIO, cast

from itops_console.events import EventKind, SessionEvent, Severity

TOOL_RESULT_PREVIEW: Final = 300
_ANSI: Final = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-_]")


def sanitize(text: str) -> str:
    """Pure: remove escape sequences and control characters except newline and tab."""
    text = _ANSI.sub("", text)
    return "".join(ch for ch in text if ch in "\n\t" or (ch.isprintable() and ch != "\x1b"))


AGENT_PREFIX: Final = "agent| "


def agent_lines(text: str) -> list[str]:
    """Model text, one prefixed line per line, so it can never look like console output (P1)."""
    if not text.strip():
        return []
    return [AGENT_PREFIX + line for line in sanitize(text).split("\n")]


def _preview(value: Any, limit: int = TOOL_RESULT_PREVIEW) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + " ..."


def _results(data: dict[str, Any]) -> list[str]:
    lines = [
        f"  device {data.get('device_id')} ({data.get('hostname')}), {data.get('os')}, "
        f"class {data.get('device_class') or 'unknown'} (from {data.get('class_source')})",
        f"  status: {str(data.get('status', '')).replace('_', ' ')}"
        + ("  [stopped reporting]" if data.get("stopped_reporting") else ""),
    ]
    for r in data.get("results", []) or []:
        lines.append(
            f"  - {r['check'].replace('_', ' ')}: {r['outcome'].replace('_', ' ').upper()}"
            f": {r['reason']}"
        )
        lines.extend(f"      advisory: {a}" for a in r.get("advisories", []))
    return lines


def format_event(event: SessionEvent) -> str | None:
    """Pure: the terminal text for one event, or None for events not shown."""
    d = event.data
    k = event.kind
    if k is EventKind.NOTICE:
        if d.get("echo"):
            return None  # the technician's own question: recorded, not printed twice
        return str(d.get("message", ""))
    if k is EventKind.SESSION_STARTED:
        return f"--- session {event.session_id} for {d.get('device_id')} ---"
    if k is EventKind.SESSION_ENDED:
        return f"--- session {event.session_id} ended ---"
    if k is EventKind.DEVICE_LIST or k is EventKind.DEVICE_PICK_LIST:
        title = "Devices:" if k is EventKind.DEVICE_LIST else "Several devices match; pick one:"
        rows = [
            f"  {i}. {x['device_id']}  {x['hostname']}  {x['assigned_person']}  ({x['os']})"
            for i, x in enumerate(cast(list[dict[str, Any]], d.get("devices") or []), start=1)
        ]
        return "\n".join([title, *rows]) if rows else "No devices."
    if k is EventKind.DEVICE_SELECTED:
        return f"Selected {d.get('device_id')} ({d.get('hostname')})."
    if k is EventKind.DEVICE_NO_MATCH:
        return f"No device matches {d.get('text')!r}."
    if k is EventKind.SCORING_STARTED:
        return f"[console] fetching evidence and scoring {d.get('device_id')} ..."
    if k is EventKind.SCORING_RESULT:
        return "\n".join(["[console] baseline results (computed by code):", *_results(d)])
    if k is EventKind.MODEL_TURN:
        calls = cast(list[str], d.get("tool_calls") or [])
        lines = []
        if calls:
            lines.append(f"[agent step {d.get('step')}] calling: {', '.join(map(str, calls))}")
        else:
            lines.append("[agent]")
        lines.extend(agent_lines(str(d.get("text") or "")))
        return "\n".join(lines) if (calls or len(lines) > 1) else "[agent] (no text)"
    if k is EventKind.TOOL_CALL:
        return f"  -> {d.get('tool')} {d.get('arguments', '')}"
    if k is EventKind.TOOL_RESULT:
        if d.get("ok"):
            return f"  <- {d.get('tool')} [{d.get('audit_ref')}] {_preview(d.get('content'))}"
        return f"  <- {d.get('tool')} REFUSED: {d.get('error')}"
    if k is EventKind.AGENT_STOPPED:
        if d.get("reason") == "answered":
            return f"[agent] done in {d.get('steps')} steps, {d.get('tokens')} tokens."
        return (
            f"[agent] stopped: {str(d.get('reason', '')).replace('_', ' ')} "
            f"after {d.get('steps')} steps, {d.get('tokens')} tokens."
        )
    if k is EventKind.LLM_UNAVAILABLE:
        return f"[agent] model unavailable: {d.get('reason')}. The scores above still stand."
    if k is EventKind.ENGINE_ERROR:
        return f"[engine] {d.get('message')}"
    if k is EventKind.ERROR:
        return f"[error] {d.get('message')}"
    return None


class TerminalPrinter:
    """An event sink that writes sanitized lines to a text stream."""

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def handle(self, event: SessionEvent) -> None:
        """Format, sanitize and write one event."""
        text = format_event(event)
        if text is None:
            return
        prefix = "! " if event.severity is not Severity.INFO else ""
        self._stream.write(sanitize(prefix + text) + "\n")
        self._stream.flush()

    def line(self, text: str) -> None:
        """Write one plain line (prompts and help), sanitized."""
        self._stream.write(sanitize(text) + "\n")
        self._stream.flush()

    def prompt(self, text: str) -> None:
        """Write a prompt without a newline."""
        self._stream.write(sanitize(text))
        self._stream.flush()
