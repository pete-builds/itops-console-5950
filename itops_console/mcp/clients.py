"""The read client: typed, time-limited calls to the engine's read server (C6; C1).

This is the only module inside ``itops_console`` that imports fastmcp
(architecture rule B2). Errors are translated at this edge: transport
failures and timeouts become ``EngineUnavailable``; a tool error becomes
``EngineRefusal`` with the server's words unchanged.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, Final, Literal

from fastmcp import Client
from pydantic import BaseModel, ConfigDict, ValidationError

from itops_console.events import JsonValue
from itops_console.mcp.evidence import EngineEvidence, EvidenceShapeError, parse_engine_evidence

DEFAULT_TIMEOUT_SECS: Final = 10.0


class EngineError(Exception):
    """Base class for engine problems."""


class EngineUnavailable(EngineError):
    """The engine could not be reached or did not answer in time."""


class EngineRefusal(EngineError):
    """The engine answered with an error; ``text`` is its words, verbatim."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class DeviceSummary(_Model):
    """One device in a list."""

    device_id: str
    hostname: str
    serial: str
    assigned_person: str
    os: str
    tdx_status: str


class DeviceCandidate(DeviceSummary):
    """A device matching free text, with what it matched on."""

    matched_on: Literal["device_id", "hostname", "serial", "assigned_person"]


class ToolResult(_Model):
    """The result of one investigation tool call."""

    tool: str
    content: dict[str, Any]
    audit_ref: str | None


def _items[T: BaseModel](content: dict[str, Any], key: str, model: type[T]) -> list[T]:
    """A required list of typed items, or EvidenceShapeError (C1)."""
    raw = content.get(key)
    if not isinstance(raw, list):
        raise EvidenceShapeError(f"the engine returned a result the console cannot read ({key})")
    try:
        return [model.model_validate(item) for item in raw]
    except ValidationError:
        raise EvidenceShapeError(
            f"the engine returned a result the console cannot read ({key})"
        ) from None


class ReadClient:
    """Typed calls to the read server over any fastmcp transport."""

    def __init__(self, transport: object, timeout_secs: float = DEFAULT_TIMEOUT_SECS) -> None:
        self._client: Client[Any] = Client(transport)
        self._timeout = timeout_secs
        self._connected = False

    async def connect(self) -> None:
        """Open the MCP session; raise EngineUnavailable if it cannot."""
        try:
            async with asyncio.timeout(self._timeout):
                await self._client.__aenter__()  # type: ignore[no-untyped-call]
        except (TimeoutError, OSError, RuntimeError) as exc:
            raise EngineUnavailable(f"cannot reach the engine ({type(exc).__name__})") from None
        self._connected = True

    async def close(self) -> None:
        """Close the session; safe to call twice."""
        if self._connected:
            self._connected = False
            await self._client.__aexit__(None, None, None)  # type: ignore[no-untyped-call]

    async def _call(self, name: str, arguments: Mapping[str, JsonValue]) -> dict[str, Any]:
        if not self._connected:
            raise EngineUnavailable("the engine session is not open")
        try:
            async with asyncio.timeout(self._timeout):
                result = await self._client.call_tool(name, dict(arguments), raise_on_error=False)
        except TimeoutError:
            raise EngineUnavailable(f"the engine did not answer {name} in time") from None
        except (OSError, RuntimeError) as exc:
            raise EngineUnavailable(f"engine call {name} failed ({type(exc).__name__})") from None
        if result.is_error:
            text = " ".join(str(getattr(block, "text", "")) for block in result.content).strip()
            raise EngineRefusal(text or f"the engine refused {name}")
        content = result.structured_content
        if not isinstance(content, dict):
            raise EngineRefusal(f"the engine returned no structured result for {name}")
        return content

    async def list_devices(self) -> list[DeviceSummary]:
        """In-scope devices (TDX active) for the numbered list (FR-DEV-1)."""
        content = await self._call("list_devices", {})
        return _items(content, "devices", DeviceSummary)

    async def list_inactive_devices(self) -> list[DeviceSummary]:
        """Devices in tools but not active in TDX (FR-SCOPE-2)."""
        content = await self._call("list_inactive_devices", {})
        return _items(content, "devices", DeviceSummary)

    async def resolve_device(self, text: str) -> list[DeviceCandidate]:
        """Candidate devices for free text (FR-DEV-2); the engine applies and limits the rule."""
        content = await self._call("resolve_device", {"text": text})
        return _items(content, "candidates", DeviceCandidate)

    async def get_evidence(self, device_id: str) -> EngineEvidence:
        """Normalized evidence for one device (FR-DEV-3); raise EvidenceShapeError if unreadable."""
        content = await self._call("get_evidence", {"device_id": device_id})
        evidence = content.get("evidence")
        if evidence is None:
            raise EvidenceShapeError("the engine returned no evidence")
        return parse_engine_evidence(evidence)

    async def call_tool(self, name: str, arguments: Mapping[str, JsonValue]) -> ToolResult:
        """Call one investigation tool; the caller has already checked the allowlist."""
        content = await self._call(name, arguments)
        audit_ref = content.get("audit_ref")
        try:
            return ToolResult(
                tool=name,
                content=content,
                audit_ref=audit_ref if isinstance(audit_ref, str) else None,
            )
        except ValidationError:  # pragma: no cover - content is already a dict
            raise EngineRefusal(f"the engine returned an unreadable result for {name}") from None
