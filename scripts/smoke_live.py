"""Live smoke test against the real gateway (risk S-2): one device, one question.

Not part of the test suite: it needs LLM_API_KEY and LLM_BASE_URL (from the
environment or .env) and network access. It prints the whole terminal
session, the elapsed time, and exits non-zero unless the agent answered after
using at least one read tool.

    uv run python scripts/smoke_live.py [device-text] [question]
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import sys
import time
from pathlib import Path

from itops_console.main import main_async
from itops_console.settings import load_settings


class ScriptedReader:
    """Feeds fixed lines to the console, then end of input."""

    def __init__(self, *lines: str) -> None:
        self._lines = list(lines)

    async def readline(self) -> str | None:
        return self._lines.pop(0) if self._lines else None


def main() -> int:
    """Run one live session and report whether the agent answered with tool use."""
    device = sys.argv[1] if len(sys.argv) > 1 else "demo-ws-003"
    question = sys.argv[2] if len(sys.argv) > 2 else "Why is this device not certified?"
    settings = load_settings(os.environ, Path(".env"))
    if not settings.model_enabled:
        sys.stderr.write("smoke_live: no LLM_API_KEY configured; nothing to test.\n")
        return 2
    out = io.StringIO()
    started = time.perf_counter()
    code = asyncio.run(
        main_async(os.environ, Path(".env"), ScriptedReader(f"device {device}", question), out)
    )
    elapsed = time.perf_counter() - started
    sys.stdout.write(out.getvalue())
    sys.stdout.write(f"\nsmoke_live: exit {code}, {elapsed:.1f} s for the whole session\n")
    transcripts = sorted(settings.transcript_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not transcripts:
        return 1
    kinds = [json.loads(line)["kind"] for line in transcripts[-1].read_text().splitlines()]
    stops = [
        json.loads(line)["data"]
        for line in transcripts[-1].read_text().splitlines()
        if json.loads(line)["kind"] == "agent_stopped"
    ]
    answered = bool(stops) and stops[-1].get("reason") == "answered"
    used_tools = "tool_result" in kinds
    sys.stdout.write(f"smoke_live: answered={answered} used_tools={used_tools}\n")
    return 0 if code == 0 and answered and used_tools else 1


if __name__ == "__main__":
    raise SystemExit(main())
