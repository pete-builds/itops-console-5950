"""The demo engine: a read-only fastmcp server over the fixture fleet (D1 to D7).

It implements only the read side of the engine contract (requirements
section 6). No tool changes anything. Every call is recorded in an
in-memory audit list and its ``audit_ref`` returned with the result.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Final

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

from demo_engine.fleet import CATALOG, MaterializedDevice, materialize

DeviceId = Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{1,64}$", description="Engine device ID")]
FreeText = Annotated[
    str, Field(max_length=1000, description="Hostname, serial, ID or person (1 to 100 characters)")
]
MAX_TEXT: Final = 100

INVESTIGATION_TOOLS: Final = (
    "mdm_device_record",
    "vulnerability_scan",
    "patch_tool_record",
    "endpoint_protection_status",
    "backup_status",
    "asset_record",
    "computer_use_record",
)


@dataclass(frozen=True)
class AuditEntry:
    """One recorded engine call (D6)."""

    audit_ref: str
    tool: str
    arguments: dict[str, Any]
    at: datetime


@dataclass
class DemoEngine:
    """The fleet for one start time, plus the audit list."""

    start: datetime
    clock: Callable[[], datetime]
    devices: dict[str, MaterializedDevice] = field(init=False)
    audit: list[AuditEntry] = field(default_factory=list)
    _counter: itertools.count[int] = field(default_factory=lambda: itertools.count(1))

    def __post_init__(self) -> None:
        self.devices = materialize(self.start)

    def record(self, tool: str, **arguments: Any) -> str:
        """Append an audit entry and return its reference."""
        ref = f"demo-{next(self._counter):06d}"
        self.audit.append(AuditEntry(ref, tool, dict(arguments), self.clock()))
        return ref

    def device(self, device_id: str) -> MaterializedDevice:
        """The device with this ID, or a tool error the console shows verbatim (D4)."""
        found = self.devices.get(device_id)
        if found is None:
            raise ToolError(f"no device with ID {device_id}")
        return found


def _summary(m: MaterializedDevice) -> dict[str, Any]:
    f = m.fixture
    return {
        "device_id": f.device_id,
        "hostname": f.hostname,
        "serial": f.serial,
        "assigned_person": f.assigned_person,
        "os": f"{f.os} {f.os_version}",
        "tdx_status": f.tdx_status,
    }


def _normalized(m: MaterializedDevice) -> dict[str, Any]:
    f = m.fixture
    evidence = {
        "device_id": f.device_id,
        "hostname": f.hostname,
        "os": f.os,
        "os_version": f.os_version,
        "k2_class": f.k2_class,
        "tdx_class": f.tdx_class,
        "tdx_status": f.tdx_status,
    }
    evidence.update(m.evidence)
    return evidence


def resolve(devices: dict[str, MaterializedDevice], text: str) -> list[dict[str, Any]]:
    """D3: exact match on ID, hostname or serial; substring on the assigned person."""
    needle = text.strip().casefold()
    if not needle:
        return []
    out = []
    for m in devices.values():
        f = m.fixture
        matched = None
        if needle == f.device_id.casefold():
            matched = "device_id"
        elif needle == f.hostname.casefold():
            matched = "hostname"
        elif needle == f.serial.casefold():
            matched = "serial"
        elif needle in f.assigned_person.casefold():
            matched = "assigned_person"
        if matched is not None:
            out.append({**_summary(m), "matched_on": matched})
    return out


def create_server(engine: DemoEngine) -> FastMCP:
    """Build the read-only MCP server over the engine's fleet."""
    server = FastMCP(
        "itops-demo-read",
        instructions="Read-only demo engine over invented fixture devices. Nothing here "
        "can change a device.",
    )

    @server.tool
    def list_devices() -> dict[str, Any]:
        """List in-scope devices (active in the asset record)."""
        ref = engine.record("list_devices")
        active = [_summary(m) for m in engine.devices.values() if m.fixture.tdx_status == "active"]
        return {"devices": active, "audit_ref": ref}

    @server.tool
    def list_inactive_devices() -> dict[str, Any]:
        """List devices still in management tools but not active in the asset record."""
        ref = engine.record("list_inactive_devices")
        rest = [_summary(m) for m in engine.devices.values() if m.fixture.tdx_status != "active"]
        return {"devices": rest, "audit_ref": ref}

    @server.tool
    def resolve_device(text: FreeText) -> dict[str, Any]:
        """Find devices by device ID, hostname, serial number or assigned person."""
        ref = engine.record("resolve_device", text=text)
        trimmed = text.strip()
        if not 1 <= len(trimmed) <= MAX_TEXT:
            raise ToolError(f"text must be 1 to {MAX_TEXT} characters after trimming")
        return {"candidates": resolve(engine.devices, trimmed), "audit_ref": ref}

    @server.tool
    def get_evidence(device_id: DeviceId) -> dict[str, Any]:
        """Normalized evidence for one device: all seven checks, classes, asset status."""
        ref = engine.record("get_evidence", device_id=device_id)
        m = engine.device(device_id)
        return {"evidence": _normalized(m), "audit_ref": ref}

    @server.tool
    def list_remediation_catalog() -> dict[str, Any]:
        """The reviewed remediation catalog: which check each fix addresses."""
        ref = engine.record("list_remediation_catalog")
        return {"entries": list(CATALOG), "audit_ref": ref}

    @server.tool
    def mdm_device_record(device_id: DeviceId) -> dict[str, Any]:
        """Device management view: OS, disk encryption, screen lock, last inventory."""
        ref = engine.record("mdm_device_record", device_id=device_id)
        m = engine.device(device_id)
        return {
            "system": "device management",
            "device_id": device_id,
            "hostname": m.fixture.hostname,
            "os": f"{m.fixture.os} {m.fixture.os_version}",
            "disk_encryption": m.evidence.get("encryption"),
            "screen_lock": m.evidence.get("screen_lock"),
            "audit_ref": ref,
        }

    @server.tool
    def vulnerability_scan(device_id: DeviceId) -> dict[str, Any]:
        """Scanner view: unpatched OS and application vulnerabilities with CVSS and KEV flag."""
        ref = engine.record("vulnerability_scan", device_id=device_id)
        m = engine.device(device_id)
        os_p = m.evidence.get("os_patching") or {}
        tp = m.evidence.get("third_party_patching") or {}
        return {
            "system": "vulnerability scanner",
            "device_id": device_id,
            "os_vulnerabilities": os_p.get("vulnerabilities", []),
            "application_vulnerabilities": [
                {"product": f["product"], "vulnerabilities": f.get("vulnerabilities", [])}
                for f in tp.get("findings", [])
                if f.get("vulnerabilities")
            ],
            "last_scan": os_p.get("reported_at"),
            "audit_ref": ref,
        }

    @server.tool
    def patch_tool_record(device_id: DeviceId) -> dict[str, Any]:
        """Patch tool view: enrollment, last check-in, missing OS and third-party patches."""
        ref = engine.record("patch_tool_record", device_id=device_id)
        m = engine.device(device_id)
        os_p = m.evidence.get("os_patching") or {}
        tp = m.evidence.get("third_party_patching") or {}
        return {
            "system": "patch tool",
            "device_id": device_id,
            "enrollment": m.evidence.get("patch_enrollment") or "no record",
            "os_release": os_p.get("os_release"),
            "vendor_supported": os_p.get("vendor_supported"),
            "missing_os_patches": os_p.get("missing", []),
            "missing_third_party_patches": [
                {"product": f["product"], **f["patch"]} for f in tp.get("findings", [])
            ],
            "third_party_inspected_at": tp.get("inspected_at"),
            "audit_ref": ref,
        }

    @server.tool
    def endpoint_protection_status(device_id: DeviceId) -> dict[str, Any]:
        """Endpoint protection console view: agent installed, version, last check-in."""
        ref = engine.record("endpoint_protection_status", device_id=device_id)
        m = engine.device(device_id)
        ep = m.evidence.get("endpoint_protection")
        return {
            "system": "endpoint protection",
            "device_id": device_id,
            "agent": "not found" if ep is None else {**ep, "version": m.fixture.agent_version},
            "audit_ref": ref,
        }

    @server.tool
    def backup_status(device_id: DeviceId) -> dict[str, Any]:
        """Backup service view: last connected and last completed per destination."""
        ref = engine.record("backup_status", device_id=device_id)
        m = engine.device(device_id)
        return {
            "system": "backup service",
            "device_id": device_id,
            "backup": m.evidence.get("backup") or "no backup client registered",
            "audit_ref": ref,
        }

    @server.tool
    def asset_record(device_id: DeviceId) -> dict[str, Any]:
        """Asset record view: status, class, assigned person, notes."""
        ref = engine.record("asset_record", device_id=device_id)
        m = engine.device(device_id)
        f = m.fixture
        return {
            "system": "asset records",
            "device_id": device_id,
            "status": f.tdx_status,
            "class": f.tdx_class or "Unknown",
            "assigned_person": f.assigned_person,
            "serial": f.serial,
            "notes": f.notes,
            "audit_ref": ref,
        }

    @server.tool
    def computer_use_record(device_id: DeviceId) -> dict[str, Any]:
        """Software-usage view: the recorded 'Computer Use' class."""
        ref = engine.record("computer_use_record", device_id=device_id)
        m = engine.device(device_id)
        return {
            "system": "software usage",
            "device_id": device_id,
            "computer_use": m.fixture.k2_class or "not recorded",
            "audit_ref": ref,
        }

    return server
