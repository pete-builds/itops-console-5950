"""The plain line-by-line terminal chat (C19; T1 to T8, FR-CHAT-1).

`devices` lists devices, a number picks one, `device <text>` finds one,
`help` and `quit`; anything else is a question about the selected device.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, Protocol

from itops_console.agent.loop import AgentLoop
from itops_console.chat.identity import DeviceIdentityResolver, IdentificationKind
from itops_console.chat.printer import TerminalPrinter
from itops_console.chat.session import ChatSession
from itops_console.events import LOGGER_NAME, EventBus, EventKind, Severity
from itops_console.mcp.clients import DeviceSummary, EngineError
from itops_console.mcp.evidence import EvidenceShapeError
from itops_console.scoring import ScoringService

MAX_LINE: Final = 2000

HELP: Final = """\
Commands:
  devices          list in-scope devices as a numbered list
  <number>         pick a device from the last list
  device <text>    find a device by ID, hostname, serial number or person
  help             show this help
  quit             end the session and exit
Anything else is a question to the agent about the selected device, for
example: why is this device not certified?"""


class CommandKind(StrEnum):
    """What one input line means."""

    DEVICES = "devices"
    PICK = "pick"
    DEVICE = "device"
    HELP = "help"
    QUIT = "quit"
    QUESTION = "question"
    EMPTY = "empty"
    INVALID = "invalid"


@dataclass(frozen=True)
class Command:
    """A parsed input line."""

    kind: CommandKind
    argument: str = ""


def parse_command(line: str) -> Command:
    """Pure: turn one input line into a command or a question (T1). Never raises."""
    if len(line) > MAX_LINE:
        return Command(CommandKind.INVALID, f"lines are limited to {MAX_LINE} characters")
    text = line.strip()
    if not text:
        return Command(CommandKind.EMPTY)
    lowered = text.casefold()
    if lowered in {"devices", "list"}:
        return Command(CommandKind.DEVICES)
    if lowered in {"help", "?"}:
        return Command(CommandKind.HELP)
    if lowered in {"quit", "exit"}:
        return Command(CommandKind.QUIT)
    if text.isdigit() and text.isascii():
        return Command(CommandKind.PICK, text)
    head, _, rest = text.partition(" ")
    if head.casefold() == "device":
        rest = rest.strip()
        if not rest:
            return Command(CommandKind.INVALID, "usage: device <hostname, serial, ID or person>")
        return Command(CommandKind.DEVICE, rest)
    return Command(CommandKind.QUESTION, text)


class LineReader(Protocol):
    """Where input lines come from; None means end of input."""

    async def readline(self) -> str | None: ...


class StdinReader:
    """Reads standard input in a worker thread so the event loop never blocks."""

    async def readline(self) -> str | None:
        line = await asyncio.to_thread(sys.stdin.readline)
        return None if line == "" else line.rstrip("\n")


class TerminalChat:
    """Reads lines until quit or end of input, one device session at a time."""

    def __init__(
        self,
        reader: LineReader,
        printer: TerminalPrinter,
        resolver: DeviceIdentityResolver,
        scoring: ScoringService,
        agent_factory: Callable[[], AgentLoop | None],
        events: EventBus,
    ) -> None:
        self._reader = reader
        self._printer = printer
        self._resolver = resolver
        self._scoring = scoring
        self._agent_factory = agent_factory
        self._events = events
        self.session: ChatSession | None = None
        self._last_list: list[DeviceSummary] = []

    async def run(self) -> None:
        """Read and handle lines until quit or end of input (T8)."""
        try:
            while True:
                name = self.session.device.device_id if self.session else "no device"
                self._printer.prompt(f"\n[{name}] > ")
                line = await self._reader.readline()
                if line is None or not await self.handle(parse_command(line)):
                    break
        finally:
            self.end_session()

    def end_session(self) -> None:
        """End the current session, if any."""
        if self.session is not None:
            self.session.end()
            self.session = None

    def _notice(self, message: str, severity: Severity = Severity.INFO) -> None:
        sid = self.session.session_id if self.session else None
        self._events.emit(EventKind.NOTICE, sid, severity, message=message)

    async def handle(self, command: Command) -> bool:
        """Dispatch one command; False ends the loop."""
        kind = command.kind
        if kind is CommandKind.EMPTY:
            return True
        if kind is CommandKind.QUIT:
            return False
        if kind is CommandKind.HELP:
            self._printer.line(HELP)
            return True
        if kind is CommandKind.INVALID:
            self._notice(command.argument, Severity.WARNING)
            return True
        try:
            if kind is CommandKind.DEVICES:
                await self._list()
            elif kind is CommandKind.PICK:
                await self._pick(int(command.argument))
            elif kind is CommandKind.DEVICE:
                await self._resolve(command.argument)
            elif kind is CommandKind.QUESTION:
                await self._ask(command.argument)
        except (EngineError, EvidenceShapeError) as exc:
            self._notice(f"engine problem: {exc}", Severity.WARNING)
        except Exception as exc:  # T9: report once, log the details, keep the chat going
            logging.getLogger(LOGGER_NAME).error(
                "unexpected error handling a %s command: %s: %s",
                kind.value,
                type(exc).__name__,
                exc,
            )
            self._notice("something went wrong; details are in the log", Severity.ERROR)
        return True

    async def _list(self) -> None:
        self._last_list = await self._resolver.list_devices()
        self._events.emit(
            EventKind.DEVICE_LIST,
            self.session.session_id if self.session else None,
            devices=[d.model_dump() for d in self._last_list],
        )

    async def _pick(self, number: int) -> None:
        if not self._last_list:
            self._notice("No list yet: type 'devices' first.", Severity.WARNING)
            return
        if not 1 <= number <= len(self._last_list):
            self._notice(f"Pick a number from 1 to {len(self._last_list)}.", Severity.WARNING)
            return
        await self._select(self._last_list[number - 1])

    async def _resolve(self, text: str) -> None:
        decision = await self._resolver.resolve(text)
        sid = self.session.session_id if self.session else None
        if decision.kind is IdentificationKind.SELECTED and decision.device is not None:
            await self._select(decision.device)
        elif decision.kind is IdentificationKind.PICK_LIST:
            self._last_list = list(decision.choices)
            self._events.emit(
                EventKind.DEVICE_PICK_LIST,
                sid,
                devices=[d.model_dump() for d in self._last_list],
            )
        else:
            self._events.emit(EventKind.DEVICE_NO_MATCH, sid, text=text)

    async def _select(self, device: DeviceSummary) -> None:
        """End the current session, start a new one and score at once (T5, T6)."""
        self.end_session()
        session = ChatSession(device, self._scoring, self._agent_factory(), self._events)
        try:
            await session.start()
        except (EngineError, EvidenceShapeError):
            session.end()  # T6: reported by the scoring service; not selected
            return
        self.session = session

    async def _ask(self, question: str) -> None:
        if self.session is None:
            self._notice(
                "Pick a device first: type 'devices' or 'device <text>'.", Severity.WARNING
            )
            return
        await self.session.ask(question)
