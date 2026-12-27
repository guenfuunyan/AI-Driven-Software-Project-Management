import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import engine, init_db
from app.main import app
from app.models import AgentMessage, AgentModelProfile, LLMProviderConfig
from app.seed import seed_database
from app.services import llm_providers

client = TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    SQLModel.metadata.drop_all(engine)
    init_db()
    seed_database()
    yield


def _login(username="admin", password="admin123"):
    r = client.post("/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_local_ai_status_and_providers():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/local-ai/status", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert "system_specs" in data
    assert data["system_specs"]["disk_free_gb"] > 0
    assert any(p["provider"] == "ollama-local" for p in data["providers"])
    assert any(p["provider"] == "lmstudio-local" for p in data["providers"])


def test_role_packs_are_selective_and_deduplicated():
    # PM pack should include PM agents and exclude developer-only required agents like 'review'
    pm_token = _login("pm", "pm123456")
    pm_pack = client.get("/local-ai/packs/me", headers={"Authorization": f"Bearer {pm_token}"}).json()
    assert pm_pack["role"] == "pm"
    assert pm_pack["requires_local_models"] is True
    pm_req_agents = {a["agent_type"] for a in pm_pack["agents"] if a["is_required"]}
    assert {"requirement", "planning", "risk", "forecast", "assignment", "po_agent"}.issubset(pm_req_agents)
    assert "review" not in pm_req_agents
    # Unique models should be fewer than total agents due to model sharing
    assert len(pm_pack["unique_models"]) < len(pm_req_agents)

    # Developer pack focuses on coding/review/tech_lead/docs
    dev_token = _login("dev", "dev123456")
    dev_pack = client.get("/local-ai/packs/me", headers={"Authorization": f"Bearer {dev_token}"}).json()
    assert dev_pack["role"] == "developer"
    dev_req_agents = {a["agent_type"] for a in dev_pack["agents"] if a["is_required"]}
    assert {"task", "review", "tech_lead_agent", "documentation"}.issubset(dev_req_agents)
    assert "forecast" not in dev_req_agents

    # Viewer role needs 0 models
    viewer_token = _login("viewer", "viewer123456")
    viewer_pack = client.get("/local-ai/packs/me", headers={"Authorization": f"Bearer {viewer_token}"}).json()
    assert viewer_pack["role"] == "viewer"
    assert viewer_pack["requires_local_models"] is False
    assert viewer_pack["total_required_disk_gb"] == 0


def test_update_agent_model_profile():
    token = _login("dev", "dev123456")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.patch(
        "/local-ai/agents/task",
        json={"model_name": "qwen2.5-coder:3b", "temperature": 0.25},
        headers=headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["model_name"] == "qwen2.5-coder:3b"
    assert body["temperature"] == 0.25
    assert body["is_installed"] is False


def test_provider_fallback_when_model_not_installed():
    """When AI_USE_MOCK=false and an agent's Ollama model isn't installed, it must fall back safely."""
    with Session(engine) as session:
        prof = session.exec(select(AgentModelProfile).where(AgentModelProfile.agent_type == "risk")).first()
        assert prof is not None
        prof.is_installed = False
        session.add(prof)
        session.commit()

        with patch.object(llm_providers.settings, "ai_use_mock", False):
            res = asyncio.run(
                llm_providers.generate_json_for_agent(
                    session=session,
                    agent_type="risk",
                    prompt="Check sprint risks",
                    mock_fn=lambda: {"risks": [{"title": "fallback-risk"}]},
                )
            )
            assert res.execution_mode == "fallback_mock"
            assert res.error_reason is not None
            assert res.data["risks"][0]["title"] == "fallback-risk"


def test_provider_ollama_adapter_and_json_repair():
    """Verifies Ollama adapter path + JSON parsing retry when first response is malformed."""
    with Session(engine) as session:
        prof = session.exec(select(AgentModelProfile).where(AgentModelProfile.agent_type == "requirement")).first()
        assert prof is not None
        prof.is_installed = True
        session.add(prof)
        session.commit()

        calls = []

        async def fake_ollama_chat(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                return "not valid json at all"
            return json.dumps({"summary": "ok from ollama", "priority_score": 0.8})

        with patch.object(llm_providers.settings, "ai_use_mock", False), patch.object(
            llm_providers, "call_ollama_chat", side_effect=fake_ollama_chat
        ):
            res = asyncio.run(
                llm_providers.generate_json_for_agent(
                    session=session,
                    agent_type="requirement",
                    prompt="Analyze login story",
                    mock_fn=lambda: {"summary": "mock"},
                )
            )
            assert res.execution_mode == "ollama"
            assert res.data["summary"] == "ok from ollama"
            assert len(calls) == 2  # initial call + 1 self-repair retry

        prof.is_installed = False
        session.add(prof)
        session.commit()


def test_multi_round_deliberation_creates_a2a_messages():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post(
        "/ai/deliberate",
        json={
            "user_story": "Tích hợp thanh toán bảo mật JWT realtime và gấp trong sprint này",
            "project_id": 1,
            "rounds": 2,
        },
        headers=headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["correlation_id"]
    assert data["rounds_executed"] == 2
    msgs = data["messages"]
    # Round 1: 3 proposals + Round 2: 3 critiques + Round 3: 1 consensus = 7 messages
    assert len(msgs) == 7
    msg_types = [m["message_type"] for m in msgs]
    assert msg_types.count("proposal") == 3
    assert msg_types.count("critique") == 3
    assert msg_types.count("consensus") == 1

    # Verify conversation history endpoint
    r_conv = client.get(f"/ai/conversations/{data['correlation_id']}", headers=headers)
    assert r_conv.status_code == 200
    assert len(r_conv.json()) == 7


def test_deliberate_sse_stream():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}
    with client.stream(
        "POST",
        "/ai/deliberate/stream",
        json={"user_story": "Thêm báo cáo KPI dự án", "project_id": 1, "rounds": 2},
        headers=headers,
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
        assert "event: message" in body
        assert "event: final" in body


def test_handoff_pipeline_runs_end_to_end():
    token = _login("pm", "pm123456")
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post(
        "/ai/pipeline/run",
        json={
            "user_story": "Xây dựng module thông báo tiến độ. Gửi cảnh báo trễ hạn. Xuất báo cáo tuần.",
            "project_id": 1,
        },
        headers=headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "completed"
    assert data["correlation_id"]
    step_agents = [s["agent_type"] for s in data["steps_executed"]]
    assert step_agents == ["requirement", "planning", "task", "assignment", "risk"]
    assert len(data["messages"]) == 10  # 5 handoff + 5 proposal messages

    with Session(engine) as session:
        stored = session.exec(
            select(AgentMessage).where(AgentMessage.correlation_id == data["correlation_id"])
        ).all()
        assert len(stored) == 10
