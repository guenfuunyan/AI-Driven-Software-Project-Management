import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import engine, init_db
from app.main import app
from app.models import Notification, Task
from app.seed import seed_database

client = TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    SQLModel.metadata.drop_all(engine)
    init_db()
    seed_database()
    # Mark one open task as overdue so the Delay Monitor deterministically flags it
    with Session(engine) as session:
        task = session.exec(select(Task).where(Task.project_id == 1, Task.status == "todo")).first()
        if task:
            task.due_date = datetime.utcnow() - timedelta(days=3)
            task.story_points = 8
            task.assignee_id = 3  # dev
            session.add(task)
            session.commit()
    yield


def _login(username="pm", password="pm123456"):
    r = client.post("/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_rag_search_retrieves_relevant_project_entities():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/autonomous-pm/rag/search", params={"project_id": 1, "q": "auth JWT dashboard"}, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["results"]) >= 1
    assert body["results"][0]["score"] > 0


def test_external_integration_dry_run_and_delay_monitor_chain():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}

    # Register a dry-run Jira connector
    r_int = client.post(
        "/autonomous-pm/integrations",
        json={
            "project_id": 1,
            "provider": "jira",
            "base_url": "https://example.atlassian.net",
            "project_key": "AIPM",
            "api_token_env": "JIRA_API_TOKEN",
            "is_enabled": True,
            "dry_run_mode": True,
        },
        headers=headers,
    )
    assert r_int.status_code == 200

    # Run Autonomous Delay Monitor chain
    r = client.post(
        "/autonomous-pm/monitor/run",
        json={"project_id": 1, "auto_notify": True, "delay_threshold": 0.45},
        headers=headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["flagged_tasks"]) >= 1
    assert len(data["notifications_sent"]) >= 1
    assert len(data["reassignment_proposals"]) >= 1
    assert len(data["messages"]) >= 2
    assert data["external_sync"][0]["mode"] == "dry_run"

    # Verify notification persisted in DB
    with Session(engine) as session:
        notifs = session.exec(select(Notification)).all()
        assert len(notifs) >= 1

    # Approve reassignment & verify rollback works
    action_id = data["reassignment_proposals"][0]["action_record_id"]
    r_exec = client.post(
        f"/ai/actions/{action_id}/execute",
        json={"action_record_id": action_id, "custom_notes": "Approved in test"},
        headers=headers,
    )
    assert r_exec.status_code == 200
    r_rb = client.post(f"/ai/actions/{action_id}/rollback", headers=headers)
    assert r_rb.status_code == 200
    assert r_rb.json()["status"] == "rolled_back"


def test_change_request_evaluation_and_hitl_decision():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}

    r = client.post(
        "/autonomous-pm/change-requests",
        json={
            "project_id": 1,
            "title": "Thêm cổng thanh toán VietQR realtime",
            "description": "Khách hàng yêu cầu bổ sung thanh toán QR kèm đối soát tự động.",
            "estimated_hours": 32,
            "requested_budget_delta": 1200,
        },
        headers=headers,
    )
    assert r.status_code == 200
    data = r.json()
    cr = data["change_request"]
    assert cr["governance_mode"] == "HITL"
    assert cr["schedule_impact_days"] > 0
    assert cr["budget_impact_usd"] >= 1200
    assert len(data["options"]) >= 2

    # PM approves phased delivery
    r_dec = client.post(
        f"/autonomous-pm/change-requests/{cr['id']}/decide",
        json={"decision": "approved", "selected_option": "approve_phased", "notes": "Triển khai MVP trước"},
        headers=headers,
    )
    assert r_dec.status_code == 200
    assert r_dec.json()["change_request"]["status"] == "approved"
