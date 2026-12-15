"""Append-only JSON Lines transcripts, one file per session (C28; E3, E4).

This is the only module that opens transcript files, and only in append mode
for writing (architecture rule B8). Directories are owner-only (0700) and
files 0600.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import IO, Final

from itops_console.events import EventKind, JsonValue, SessionEvent, Severity
from itops_console.files import ensure_private_dir

SESSION_ID: Final = re.compile(r"^[0-9a-f]{16}$")


@dataclass(frozen=True)
class TranscriptRecord:
    """One line of a transcript."""

    seq: int
    at: datetime
    session_id: str
    kind: EventKind
    severity: Severity
    data: dict[str, JsonValue] = field(default_factory=dict)


def to_line(record: TranscriptRecord) -> str:
    """One JSON line, no trailing newline."""
    return json.dumps(
        {
            "seq": record.seq,
            "at": record.at.isoformat(),
            "session_id": record.session_id,
            "kind": record.kind.value,
            "severity": record.severity.value,
            "data": record.data,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def from_line(line: str) -> TranscriptRecord:
    """Parse one JSON line (round-trip with to_line, TST-PBT-3)."""
    raw = json.loads(line)
    return TranscriptRecord(
        seq=int(raw["seq"]),
        at=datetime.fromisoformat(raw["at"]),
        session_id=str(raw["session_id"]),
        kind=EventKind(raw["kind"]),
        severity=Severity(raw["severity"]),
        data=dict(raw["data"]),
    )


class TranscriptWriter:
    """An event sink that appends each session's events to its own file."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._files: dict[str, IO[str]] = {}
        self._seq: dict[str, int] = {}

    def path_for(self, session_id: str) -> Path:
        """The transcript path for a session; refuses anything but a 16-hex ID."""
        if not SESSION_ID.fullmatch(session_id):
            raise ValueError("session ID must be 16 lowercase hex characters")
        return self._directory / f"{session_id}.jsonl"

    def _open(self, session_id: str) -> IO[str]:
        handle = self._files.get(session_id)
        if handle is None:
            ensure_private_dir(self._directory)
            fd = os.open(self.path_for(session_id), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            handle = os.fdopen(fd, "a", encoding="utf-8")
            self._files[session_id] = handle
        return handle

    def handle(self, event: SessionEvent) -> None:
        """Append the event to its session's file; ignore events with no session (E3)."""
        if event.session_id is None:
            return
        seq = self._seq.get(event.session_id, 0) + 1
        self._seq[event.session_id] = seq
        record = TranscriptRecord(
            seq, event.at, event.session_id, event.kind, event.severity, event.data
        )
        handle = self._open(event.session_id)
        handle.write(to_line(record) + "\n")
        handle.flush()
        if event.kind is EventKind.SESSION_ENDED:
            handle.close()
            del self._files[event.session_id]

    def close(self) -> None:
        """Close every open transcript file."""
        for handle in self._files.values():
            handle.close()
        self._files.clear()
