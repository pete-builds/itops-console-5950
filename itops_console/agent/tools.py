"""The model's capability boundary: allowlisted read tools for one device (C13; A2 to A4).

Refusals are returned as tool errors (data for the model), never raised.
Nothing here imports the MCP client; it receives a read-tools Protocol
(adapted rule B4). There is no tool that changes anything.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Protocol

from itops_console.events import JsonValue

MAX_ARGUMENT_CHARS: Final = 2000


class ReadResult(Protocol):
    """What a read call returns (satisfied by the MCP client's ToolResult)."""

    @property
    def content(self) -> dict[str, Any]: ...

    @property
    def audit_ref(self) -> str | None: ...


class ReadTools(Protocol):
    """The read side of the engine the registry may call."""

    async def call_tool(self, name: str, arguments: Mapping[str, JsonValue]) -> ReadResult: ...


@dataclass(frozen=True)
class ToolSpec:
    """One tool the model may call."""

    name: str
    description: str
    needs_device: bool


READ_TOOLS: Final[tuple[ToolSpec, ...]] = (
    ToolSpec(
        "mdm_device_record", "Device management view: OS, disk encryption, screen lock.", True
    ),
    ToolSpec(
        "vulnerability_scan", "Scanner view: unpatched vulnerabilities with CVSS and KEV.", True
    ),
    ToolSpec("patch_tool_record", "Patch tool view: enrollment, check-in, missing patches.", True),
    ToolSpec("endpoint_protection_status", "Endpoint protection agent: installed, check-in.", True),
    ToolSpec(
        "backup_status", "Backup service: last connected, last completed per destination.", True
    ),
    ToolSpec("asset_record", "Asset record: status, class, assigned person, notes.", True),
    ToolSpec("computer_use_record", "Software usage: recorded 'Computer Use' class.", True),
    ToolSpec("list_remediation_catalog", "The reviewed remediation catalog.", False),
)
READ_TOOL_ALLOWLIST: Final = frozenset(t.name for t in READ_TOOLS)


@dataclass(frozen=True)
class ToolOutcome:
    """The result of one requested call, ready to hand back to the model."""

    call_id: str
    name: str
    ok: bool
    content: dict[str, Any] | str
    audit_ref: str | None
    error: str | None


class ToolRegistry:
    """Validates and dispatches the model's tool calls."""

    def __init__(self, read: ReadTools, specs: tuple[ToolSpec, ...] = READ_TOOLS) -> None:
        for spec in specs:
            if spec.name not in READ_TOOL_ALLOWLIST:
                raise ValueError(f"tool {spec.name} is not on the read allowlist")
        self._read = read
        self._specs = {s.name: s for s in specs}

    def names(self) -> frozenset[str]:
        """The tool names the model may call."""
        return frozenset(self._specs)

    def openai_tools(self) -> list[dict[str, Any]]:
        """Tool definitions in OpenAI format."""
        tools = []
        for spec in self._specs.values():
            params: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
            if spec.needs_device:
                params["properties"]["device_id"] = {
                    "type": "string",
                    "description": "The selected device's ID",
                }
                params["required"] = ["device_id"]
            params["additionalProperties"] = False
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": params,
                    },
                }
            )
        return tools

    @staticmethod
    def _refuse(call_id: str, name: str, error: str) -> ToolOutcome:
        return ToolOutcome(call_id, name, False, {"error": error}, None, error)

    async def call(
        self, call_id: str, name: str, arguments_json: str, device_id: str
    ) -> ToolOutcome:
        """Validate arguments, dispatch, and return the result as data (A2 to A4)."""
        spec = self._specs.get(name)
        if spec is None:
            return self._refuse(call_id, name, f"tool {name!r} is not available")
        if not isinstance(arguments_json, str):
            return self._refuse(call_id, name, "arguments must be JSON text")
        if len(arguments_json) > MAX_ARGUMENT_CHARS:
            return self._refuse(call_id, name, "arguments are too long")
        try:
            arguments = json.loads(arguments_json or "{}")
        except (json.JSONDecodeError, TypeError, ValueError):
            return self._refuse(call_id, name, "arguments are not valid JSON")
        if not isinstance(arguments, dict):
            return self._refuse(call_id, name, "arguments must be a JSON object")
        expected = {"device_id"} if spec.needs_device else set()
        if set(arguments) != expected:
            return self._refuse(call_id, name, f"arguments must be exactly {sorted(expected)}")
        if spec.needs_device and arguments["device_id"] != device_id:
            return self._refuse(
                call_id, name, f"only the selected device ({device_id}) may be read"
            )
        try:
            result = await self._read.call_tool(name, arguments)
        except Exception as exc:  # engine refusals and outages become data for the model
            text = getattr(exc, "text", None) or str(exc) or type(exc).__name__
            return self._refuse(call_id, name, f"the engine could not answer: {text}")
        return ToolOutcome(call_id, name, True, result.content, result.audit_ref, None)
