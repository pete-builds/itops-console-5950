"""Test doubles: a fixed clock and a sink that records events."""

from __future__ import annotations

from datetime import datetime

from itops_console.events import SessionEvent
from tests.support.builders import NOW


class FixedClock:
    """A clock that returns the same time until moved."""

    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


class RecordingSink:
    """Keeps every event it receives."""

    def __init__(self) -> None:
        self.events: list[SessionEvent] = []

    def handle(self, event: SessionEvent) -> None:
        self.events.append(event)

    def kinds(self) -> list[str]:
        return [e.kind.value for e in self.events]


class FailingSink:
    """Raises on every event, like a full disk."""

    def handle(self, event: SessionEvent) -> None:
        raise OSError("disk full")
