"""One conversation about one device (C17; T5 to T7, A1, A9).

Starting a session scores the device at once; the model only ever sees the
results as fixed facts. Follow-up questions keep this device's history.
"""

from __future__ import annotations

import secrets
from typing import Any

from itops_console.agent.loop import AgentLoop, AgentOutcome
from itops_console.agent.prompts import facts_message, system_prompt
from itops_console.baseline.models import DeviceReport
from itops_console.events import EventBus, EventKind
from itops_console.mcp.clients import DeviceSummary
from itops_console.scoring import ScoringService, report_data


def new_session_id() -> str:
    """16 random lowercase hex characters (the transcript file name)."""
    return secrets.token_hex(8)


class ChatSession:
    """A device conversation: score, then answer questions with the agent."""

    def __init__(
        self,
        device: DeviceSummary,
        scoring: ScoringService,
        agent: AgentLoop | None,
        events: EventBus,
        session_id: str | None = None,
    ) -> None:
        self.session_id = session_id or new_session_id()
        self.device = device
        self._scoring = scoring
        self._agent = agent
        self._events = events
        self.report: DeviceReport | None = None
        self.history: list[dict[str, Any]] = []
        self._facts: dict[str, Any] | None = None

    async def start(self) -> DeviceReport:
        """Open the transcript and score the device at once (T5, FR-DEV-3)."""
        self._events.emit(
            EventKind.SESSION_STARTED,
            self.session_id,
            device_id=self.device.device_id,
            hostname=self.device.hostname,
        )
        self.report = await self._scoring.score_device(self.device.device_id, self.session_id)
        # T6: announced and recorded as selected only after scoring succeeded.
        self._events.emit(
            EventKind.DEVICE_SELECTED,
            self.session_id,
            device_id=self.device.device_id,
            hostname=self.device.hostname,
        )
        self._facts = facts_message(report_data(self.report))
        return self.report

    async def ask(self, question: str) -> AgentOutcome | None:
        """Run the agent with the fixed facts and this device's history (A1, A9)."""
        if self._agent is None:
            self._events.emit(
                EventKind.NOTICE,
                self.session_id,
                message="No model is configured (scoring-only mode). Set LLM_API_KEY and "
                "LLM_BASE_URL in .env to ask questions.",
            )
            return None
        if self._facts is None:
            raise RuntimeError("the session has not been started")
        prefix = [{"role": "system", "content": system_prompt()}, self._facts]
        user = {"role": "user", "content": question}
        self._events.emit(EventKind.NOTICE, self.session_id, message=f"you> {question}", echo=True)
        outcome = await self._agent.run(
            [*prefix, *self.history, user], self.session_id, self.device.device_id
        )
        self.history = list(outcome.messages[len(prefix) :])
        return outcome

    def end(self) -> None:
        """Close this session's transcript."""
        self._events.emit(EventKind.SESSION_ENDED, self.session_id)
