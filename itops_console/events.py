"""Session events and the bus that redacts them and hands them to every sink (C27).

Every step a person or the agent takes is one event. Sinks run in a fixed
order (transcript, log, terminal); secrets are removed before any sink sees
an event (E2), and one failing sink never stops the others (E6).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Protocol

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
type Clock = Callable[[], datetime]

REDACTED = "[redacted]"
LOGGER_NAME = "itops_console"


class EventKind(StrEnum):
    """Read-path event kinds (approval kinds were dropped by the scope change)."""

    SESSION_STARTED = "session_started"
    SESSION_ENDED = "session_ended"
    NOTICE = "notice"
    DEVICE_LIST = "device_list"
    DEVICE_PICK_LIST = "device_pick_list"
    DEVICE_SELECTED = "device_selected"
    DEVICE_NO_MATCH = "device_no_match"
    SCORING_STARTED = "scoring_started"
    SCORING_RESULT = "scoring_result"
    MODEL_TURN = "model_turn"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    AGENT_STOPPED = "agent_stopped"
    LLM_UNAVAILABLE = "llm_unavailable"
    ENGINE_ERROR = "engine_error"
    ERROR = "error"


class Severity(StrEnum):
    """Event severity."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class SessionEvent:
    """One step, already redacted."""

    kind: EventKind
    at: datetime
    session_id: str | None
    severity: Severity
    data: dict[str, JsonValue] = field(default_factory=dict)


class EventSink(Protocol):
    """Anything that receives events: transcript, log, terminal."""

    def handle(self, event: SessionEvent) -> None: ...


def redact(value: JsonValue, secrets: Sequence[str]) -> JsonValue:
    """Replace every secret value inside strings, lists and dicts (E2)."""
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, REDACTED)
        return value
    if isinstance(value, list):
        return [redact(v, secrets) for v in value]
    if isinstance(value, dict):
        return {redact(k, secrets): redact(v, secrets) for k, v in value.items()}  # type: ignore[misc]
    return value


class EventBus:
    """Builds, redacts and dispatches events to sinks in a fixed order."""

    def __init__(self, sinks: Sequence[EventSink], clock: Clock, secrets: Sequence[str]) -> None:
        self._sinks = list(sinks)
        self._clock = clock
        self._secrets = [s for s in secrets if s]
        self._failed: set[int] = set()

    def add_sink(self, sink: EventSink) -> None:
        """Register one more sink at the end (U3 adds the terminal printer)."""
        self._sinks.append(sink)

    def emit(
        self,
        kind: EventKind,
        session_id: str | None,
        severity: Severity = Severity.INFO,
        **data: JsonValue,
    ) -> SessionEvent:
        """Redact, build, and hand the event to every sink."""
        clean = redact(dict(data), self._secrets)
        assert isinstance(clean, dict)
        event = SessionEvent(kind, self._clock(), session_id, severity, clean)
        for index, sink in enumerate(self._sinks):
            try:
                sink.handle(event)
            except Exception as exc:
                if index not in self._failed:
                    self._failed.add(index)
                    message = (
                        f"a record sink ({type(sink).__name__}) failed "
                        f"({type(exc).__name__}); other outputs continue"
                    )
                    if getattr(sink, "is_log_sink", False):
                        sys.stderr.write(f"itops-console: {message}\n")
                    else:
                        logging.getLogger(LOGGER_NAME).error(message)
        return event
