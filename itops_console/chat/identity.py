"""Code, not the model, decides which device the technician means (C18; T3, FR-DEV-2)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from itops_console.mcp.clients import DeviceCandidate, DeviceSummary


class IdentificationKind(StrEnum):
    """The three possible results of resolving free text."""

    SELECTED = "selected"
    PICK_LIST = "pick_list"
    NO_MATCH = "no_match"


@dataclass(frozen=True)
class Identification:
    """The decision: one device, a pick-list, or nothing."""

    kind: IdentificationKind
    device: DeviceSummary | None = None
    choices: tuple[DeviceSummary, ...] = ()


def decide(candidates: Sequence[DeviceSummary]) -> Identification:
    """Pure: one candidate is selected, several give a pick-list, none gives no match."""
    if len(candidates) == 1:
        return Identification(IdentificationKind.SELECTED, device=candidates[0])
    if len(candidates) > 1:
        return Identification(IdentificationKind.PICK_LIST, choices=tuple(candidates))
    return Identification(IdentificationKind.NO_MATCH)


class DeviceReader(Protocol):
    """The read client methods the resolver needs."""

    async def list_devices(self) -> list[DeviceSummary]: ...

    async def resolve_device(self, text: str) -> list[DeviceCandidate]: ...


class DeviceIdentityResolver:
    """Lists devices and resolves free text through the engine."""

    def __init__(self, read: DeviceReader) -> None:
        self._read = read

    async def list_devices(self) -> list[DeviceSummary]:
        """In-scope devices for the numbered list."""
        return await self._read.list_devices()

    async def resolve(self, text: str) -> Identification:
        """Resolve free text and decide (never silently picks among several)."""
        return decide(await self._read.resolve_device(text))
