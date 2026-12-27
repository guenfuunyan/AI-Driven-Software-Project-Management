import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import ExternalIntegration
from app.services.external_connectors import (
    _is_transient_status,
    _sent_event_fingerprints,
    push_event_to_integration,
)


class _FakeSession:
    def __init__(self) -> None:
        self.added = []
        self.commits = 0

    def add(self, value) -> None:
        self.added.append(value)

    def commit(self) -> None:
        self.commits += 1


def test_transient_status_classifier():
    assert _is_transient_status(408)
    assert _is_transient_status(429)
    assert _is_transient_status(503)
    assert not _is_transient_status(400)
    assert not _is_transient_status(404)


def test_dry_run_deduplicates_identical_event():
    async def run() -> None:
        _sent_event_fingerprints.clear()
        session = _FakeSession()
        integration = ExternalIntegration(
            id=9001,
            project_id=1,
            provider="jira",
            base_url="",
            project_key="AIPM",
            dry_run_mode=True,
        )
        payload = {"title": "AI PM Alert", "description": "Task at risk"}

        first = await push_event_to_integration(session, integration, "delay_monitor_alert", payload)
        second = await push_event_to_integration(session, integration, "delay_monitor_alert", payload)

        assert first["status"] == "simulated_ok"
        assert second["status"] == "duplicate"
        assert first["fingerprint"] == second["fingerprint"]

    asyncio.run(run())
