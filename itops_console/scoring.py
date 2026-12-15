"""Fetch, adapt and score one device, recording each step (C11; C3, C4)."""

from __future__ import annotations

from itops_console.baseline.certification import score_device
from itops_console.baseline.models import DeviceReport, Policy
from itops_console.events import Clock, EventBus, EventKind, Severity
from itops_console.mcp.clients import EngineError, ReadClient
from itops_console.mcp.evidence import EvidenceShapeError, to_device_evidence


def report_data(report: DeviceReport) -> dict[str, object]:
    """The scoring result as plain JSON values, for events and the model's facts."""
    return {
        "device_id": report.device_id,
        "hostname": report.hostname,
        "os": f"{report.os.value} {report.os_version}",
        "device_class": None if report.device_class is None else report.device_class.value,
        "class_source": report.class_source,
        "status": report.status.value,
        "stopped_reporting": report.stopped_reporting,
        "scored_at": report.scored_at.isoformat(),
        "results": [
            {
                "check": r.check.value,
                "outcome": r.outcome.value,
                "reason": r.reason,
                "advisories": [a.message for a in r.advisories],
                "details": [f"{d.label}: {d.value}" for d in r.details],
            }
            for r in report.results
        ],
    }


class ScoringService:
    """Scores a device with fresh evidence and the real current time."""

    def __init__(self, read: ReadClient, policy: Policy, clock: Clock, events: EventBus) -> None:
        self._read = read
        self._policy = policy
        self._clock = clock
        self._events = events

    async def score_device(self, device_id: str, session_id: str) -> DeviceReport:
        """Fetch, adapt and score one device; emit the console-initiated scoring step."""
        self._events.emit(EventKind.SCORING_STARTED, session_id, device_id=device_id)
        try:
            engine = await self._read.get_evidence(device_id)
            evidence = to_device_evidence(engine)
        except (EngineError, EvidenceShapeError) as exc:
            self._events.emit(
                EventKind.ENGINE_ERROR,
                session_id,
                Severity.WARNING,
                device_id=device_id,
                message=str(exc),
            )
            raise
        report = score_device(evidence, self._policy, self._clock())
        self._events.emit(EventKind.SCORING_RESULT, session_id, **report_data(report))  # type: ignore[arg-type]
        return report
