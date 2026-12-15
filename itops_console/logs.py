"""Structured JSON logs to one local directory, redacted (C29; E5, SEC-REQ-10).

Library loggers (fastmcp, mcp, httpx, openai) are kept at WARNING and above,
go to the log file only, and never reach the terminal (NFR Q7).
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from itops_console.events import LOGGER_NAME, REDACTED, SessionEvent, Severity
from itops_console.files import ensure_private_dir

QUIET_LIBRARIES: Final = ("fastmcp", "mcp", "httpx", "httpcore", "openai", "FastMCP")
_LEVELS: Final = {
    Severity.INFO: logging.INFO,
    Severity.WARNING: logging.WARNING,
    Severity.ERROR: logging.ERROR,
}


class RedactingFilter(logging.Filter):
    """Replaces secret values in the formatted message before it is written."""

    def __init__(self, secrets: Sequence[str]) -> None:
        super().__init__()
        self._secrets = [s for s in secrets if s]

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for secret in self._secrets:
            message = message.replace(secret, REDACTED)
        record.msg = message
        record.args = None
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line: timestamp, level, logger, session, kind, message."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "session_id": getattr(record, "session_id", None),
            "kind": getattr(record, "kind", None),
            "message": record.getMessage(),
        }
        return json.dumps(payload, ensure_ascii=False, default=str)


class PrivateRotatingFileHandler(logging.handlers.TimedRotatingFileHandler):
    """Rotates at midnight; every file it opens, including after rotation, is 0600 (L1)."""

    def _open(self):  # type: ignore[no-untyped-def]  # signature fixed by the stdlib
        fd = os.open(self.baseFilename, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.chmod(self.baseFilename, 0o600)
        return os.fdopen(fd, "a", encoding=self.encoding)


def _replace_handlers(logger: logging.Logger, handler: logging.Handler) -> None:
    for old in list(logger.handlers):
        logger.removeHandler(old)
        if old is not handler:
            old.close()  # L3: never drop an open file
    logger.addHandler(handler)


def configure_logging(
    log_dir: Path, secrets: Sequence[str], retention_days: int = 90
) -> logging.Logger:
    """JSON lines to the local log directory, redacted, kept at least retention_days."""
    ensure_private_dir(log_dir)
    path = log_dir / "itops-console.log"
    handler = PrivateRotatingFileHandler(
        path, when="midnight", backupCount=retention_days, encoding="utf-8", utc=True
    )
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactingFilter(secrets))

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    _replace_handlers(logger, handler)
    logger.propagate = False

    for name in QUIET_LIBRARIES:
        lib = logging.getLogger(name)
        lib.setLevel(logging.WARNING)
        _replace_handlers(lib, handler)
        lib.propagate = False
    return logger


class LogSink:
    """An event sink that logs every event (C29)."""

    is_log_sink = True  # the bus reports this sink's own failures to stderr (E6)

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def handle(self, event: SessionEvent) -> None:
        """Log the event at its severity with its kind and session ID."""
        self._logger.log(
            _LEVELS[event.severity],
            json.dumps(event.data, ensure_ascii=False, default=str),
            extra={"session_id": event.session_id, "kind": event.kind.value},
        )
