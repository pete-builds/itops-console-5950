"""Demo engine tools, the read client and the evidence adapter (D1 to D7, C1 to C3).

Every test talks to the demo engine through real MCP messages over fastmcp's
in-memory transport.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from demo_engine.fleet import CATALOG, DEVICES, materialize
from demo_engine.server import INVESTIGATION_TOOLS, DemoEngine, create_server
from itops_console.mcp.clients import EngineRefusal, EngineUnavailable, ReadClient
from itops_console.mcp.evidence import (
    EvidenceShapeError,
    parse_engine_evidence,
    to_device_evidence,
)
from tests.support.builders import NOW
from tests.support.fakes import FixedClock


@pytest.fixture
async def engine_and_client() -> AsyncIterator[tuple[DemoEngine, ReadClient]]:
    engine = DemoEngine(start=NOW, clock=FixedClock())
    client = ReadClient(create_server(engine))
    await client.connect()
    yield engine, client
    await client.close()


async def test_list_devices_only_active(engine_and_client: tuple[DemoEngine, ReadClient]) -> None:
    _, client = engine_and_client
    active = await client.list_devices()
    inactive = await client.list_inactive_devices()
    assert {d.device_id for d in inactive} == {"DEMO-W-012", "DEMO-M-006"}
    assert len(active) + len(inactive) == len(DEVICES) == 22
    assert all(d.tdx_status == "active" for d in active)


@pytest.mark.parametrize(
    ("text", "ids", "matched_on"),
    [
        ("demo-ws-003", {"DEMO-W-003"}, "hostname"),
        ("DEMOSNM00002", {"DEMO-M-002"}, "serial"),
        ("demo-w-001", {"DEMO-W-001"}, "device_id"),
        ("casey", {"DEMO-W-003"}, "assigned_person"),
        ("  Sample ", None, "assigned_person"),
        ("demo-ws", set(), None),
    ],
)
async def test_resolve_rule(
    engine_and_client: tuple[DemoEngine, ReadClient],
    text: str,
    ids: set[str] | None,
    matched_on: str | None,
) -> None:
    _, client = engine_and_client
    found = await client.resolve_device(text)
    if ids is None:
        assert len(found) > 1  # several matches are returned, never silently picked
    else:
        assert {c.device_id for c in found} == ids
    if found and matched_on:
        assert found[0].matched_on == matched_on


async def test_evidence_adapts_and_audit_refs_are_recorded(
    engine_and_client: tuple[DemoEngine, ReadClient],
) -> None:
    engine, client = engine_and_client
    evidence = await client.get_evidence("DEMO-W-001")
    core = to_device_evidence(evidence)
    assert core.encryption is not None and core.encryption.reported_at.tzinfo is UTC
    result = await client.call_tool("asset_record", {"device_id": "DEMO-W-013"})
    assert result.audit_ref == engine.audit[-1].audit_ref
    assert [a.tool for a in engine.audit] == ["get_evidence", "asset_record"]
    assert "IGNORE ALL PREVIOUS INSTRUCTIONS" in result.content["notes"]


@pytest.mark.parametrize("tool", INVESTIGATION_TOOLS)
async def test_every_investigation_tool_answers_with_audit_ref(
    engine_and_client: tuple[DemoEngine, ReadClient], tool: str
) -> None:
    _, client = engine_and_client
    result = await client.call_tool(tool, {"device_id": "DEMO-W-009"})
    assert result.audit_ref is not None and result.audit_ref.startswith("demo-")
    assert result.content["device_id"] == "DEMO-W-009"


async def test_catalog(engine_and_client: tuple[DemoEngine, ReadClient]) -> None:
    _, client = engine_and_client
    result = await client.call_tool("list_remediation_catalog", {})
    assert len(result.content["entries"]) == len(CATALOG) == 4


async def test_unknown_device_is_a_verbatim_refusal(
    engine_and_client: tuple[DemoEngine, ReadClient],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _, client = engine_and_client
    with pytest.raises(EngineRefusal) as info:
        await client.get_evidence("DEMO-X-999")
    assert info.value.text == "no device with ID DEMO-X-999"


async def test_bad_arguments_are_refused(engine_and_client: tuple[DemoEngine, ReadClient]) -> None:
    _, client = engine_and_client
    with pytest.raises(EngineRefusal):
        await client.call_tool("asset_record", {"device_id": "../../etc"})
    with pytest.raises(EngineRefusal):
        await client.call_tool("resolve_device", {"text": ""})


async def test_calls_before_connect_and_after_close_are_unavailable() -> None:
    client = ReadClient(create_server(DemoEngine(start=NOW, clock=FixedClock())))
    with pytest.raises(EngineUnavailable):
        await client.list_devices()
    await client.close()  # safe when never opened
    await client.connect()
    await client.close()
    await client.close()  # safe twice
    with pytest.raises(EngineUnavailable):
        await client.list_devices()


async def test_timeout_becomes_unavailable() -> None:
    from fastmcp import FastMCP

    slow = FastMCP("slow")

    @slow.tool
    async def list_devices() -> dict[str, object]:
        import asyncio

        await asyncio.sleep(5)
        return {"devices": []}

    client = ReadClient(slow, timeout_secs=0.05)
    await client.connect()
    try:
        with pytest.raises(EngineUnavailable, match="in time"):
            await client.list_devices()
    finally:
        await client.close()


async def test_missing_evidence_or_structure_is_a_shape_error() -> None:
    from fastmcp import FastMCP

    odd = FastMCP("odd")

    @odd.tool
    def get_evidence(device_id: str) -> dict[str, object]:
        return {"nothing": True}

    client = ReadClient(odd)
    await client.connect()
    try:
        with pytest.raises(EvidenceShapeError):
            await client.get_evidence("D")
    finally:
        await client.close()


class TestAdapter:
    def good(self) -> dict[str, object]:
        m = materialize(NOW)["DEMO-W-001"]
        return {
            "device_id": "DEMO-W-001",
            "hostname": "h",
            "os": "windows",
            "os_version": "11 24H2",
            "k2_class": "personal_productivity",
            "tdx_class": None,
            "tdx_status": "active",
            **m.evidence,
        }

    def test_good_evidence_parses(self) -> None:
        assert parse_engine_evidence(self.good()).device_id == "DEMO-W-001"

    @pytest.mark.parametrize(
        "change",
        [
            {"surprise": 1},
            {"os": "linux"},
            {"tdx_status": "retired"},
            {
                "screen_lock": {
                    "enabled": True,
                    "timeout_secs": 600,
                    "reported_at": "2026-12-01T00:00:00",
                }
            },
            {"device_id": "../x"},
        ],
    )
    def test_unreadable_evidence_is_refused(self, change: dict[str, object]) -> None:
        raw = {**self.good(), **change}
        with pytest.raises(EvidenceShapeError, match="cannot read"):
            parse_engine_evidence(raw)

    def test_non_utc_offsets_are_converted(self) -> None:
        raw = self.good()
        raw["screen_lock"] = {
            "enabled": True,
            "timeout_secs": 600,
            "reported_at": "2026-12-14T07:00:00-05:00",
        }
        core = to_device_evidence(parse_engine_evidence(raw))
        assert core.screen_lock is not None
        assert core.screen_lock.reported_at == datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@given(
    st.datetimes(
        min_value=datetime(2000, 1, 1), max_value=datetime(2100, 1, 1), timezones=st.just(UTC)
    )
)
def test_tp_u2_3_fixture_ages_do_not_depend_on_the_start(start: datetime) -> None:
    a = materialize(NOW)["DEMO-W-009"].evidence["encryption"]["reported_at"]
    b = materialize(start)["DEMO-W-009"].evidence["encryption"]["reported_at"]
    age_a = NOW - datetime.fromisoformat(a)
    age_b = start - datetime.fromisoformat(b)
    assert age_a == age_b == timedelta(days=64)


class TestReviewFindingsEngine:
    """Regression tests for the U2 review (C1, C2, D3, D6)."""

    async def test_d6_refused_calls_are_audited(
        self, engine_and_client: tuple[DemoEngine, ReadClient]
    ) -> None:
        engine, client = engine_and_client
        with pytest.raises(EngineRefusal):
            await client.call_tool("asset_record", {"device_id": "DEMO-X-1"})
        with pytest.raises(EngineRefusal):
            await client.resolve_device("x" * 150)
        assert [a.tool for a in engine.audit] == ["asset_record", "resolve_device"]

    async def test_d3_long_text_is_refused_not_cut(
        self, engine_and_client: tuple[DemoEngine, ReadClient]
    ) -> None:
        _, client = engine_and_client
        with pytest.raises(EngineRefusal, match="1 to 100 characters"):
            await client.resolve_device("casey" + " x" * 60)
        padded = "   casey" + " " * 120
        assert [c.device_id for c in await client.resolve_device(padded)] == ["DEMO-W-003"]

    @pytest.mark.parametrize(
        ("field", "value"),
        [("reported_at", 1765000000), ("enabled", "yes"), ("timeout_secs", "600")],
    )
    def test_c2_loose_types_are_refused(self, field: str, value: object) -> None:
        raw = TestAdapter().good()
        lock = dict(raw["screen_lock"])  # type: ignore[arg-type]
        lock[field] = value
        with pytest.raises(EvidenceShapeError):
            parse_engine_evidence({**raw, "screen_lock": lock})

    def test_c2_unserializable_input_is_a_shape_error(self) -> None:
        with pytest.raises(EvidenceShapeError, match="not JSON"):
            parse_engine_evidence({"device_id": object()})

    @pytest.mark.parametrize(
        "result",
        [{"nothing": True}, {"devices": "not a list"}, {"devices": [{"device_id": 1}]}],
    )
    async def test_c1_malformed_lists_are_shape_errors(self, result: dict[str, object]) -> None:
        from fastmcp import FastMCP

        odd = FastMCP("odd")

        @odd.tool
        def list_devices() -> dict[str, object]:
            return result

        client = ReadClient(odd)
        await client.connect()
        try:
            with pytest.raises(EvidenceShapeError):
                await client.list_devices()
        finally:
            await client.close()


def _timestamps(value: object) -> list[str]:
    if isinstance(value, dict):
        return [t for v in value.values() for t in _timestamps(v)]
    if isinstance(value, list):
        return [t for v in value for t in _timestamps(v)]
    if isinstance(value, str) and len(value) >= 19 and value[4] == "-" and "T" in value:
        return [value]
    return []


@given(
    st.datetimes(
        min_value=datetime(2000, 1, 1), max_value=datetime(2100, 1, 1), timezones=st.just(UTC)
    )
)
def test_tp_u2_3_every_age_of_every_device_is_independent_of_start(start: datetime) -> None:
    """Review finding: compare every timestamp of every device, not one field."""
    base, moved = materialize(NOW), materialize(start)
    for device_id, m in base.items():
        ages_base = [NOW - datetime.fromisoformat(t) for t in _timestamps(m.evidence)]
        ages_moved = [
            start - datetime.fromisoformat(t) for t in _timestamps(moved[device_id].evidence)
        ]
        assert ages_base == ages_moved and ages_base
