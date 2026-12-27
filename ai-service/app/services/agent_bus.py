import json
import uuid
from typing import Any, Callable, Optional

from sqlmodel import Session, select

from ..models import AgentMessage
from .llm_providers import LLMCallResult, generate_json_for_agent


def serialize_message(msg: AgentMessage) -> dict[str, Any]:
    return {
        "id": msg.id,
        "correlation_id": msg.correlation_id,
        "deliberation_id": msg.deliberation_id,
        "project_id": msg.project_id,
        "round_number": msg.round_number,
        "sender_agent": msg.sender_agent,
        "receiver_agent": msg.receiver_agent,
        "message_type": msg.message_type,
        "content_json": msg.content_json,
        "execution_mode": msg.execution_mode,
        "model_used": msg.model_used,
        "latency_ms": msg.latency_ms,
        "created_at": msg.created_at.isoformat() if msg.created_at else "",
    }


def get_conversation_messages(session: Session, correlation_id: str) -> list[AgentMessage]:
    return session.exec(
        select(AgentMessage)
        .where(AgentMessage.correlation_id == correlation_id)
        .order_by(AgentMessage.round_number, AgentMessage.id)
    ).all()


class AgentBus:
    """
    Lightweight single-machine Agent-to-Agent (A2A) Message Bus.
    Persists every inter-agent proposal, critique, handoff, and consensus message to SQLite/PostgreSQL.
    """

    def __init__(
        self,
        session: Session,
        project_id: Optional[int] = None,
        correlation_id: Optional[str] = None,
        deliberation_id: Optional[int] = None,
    ) -> None:
        self.session = session
        self.project_id = project_id
        self.deliberation_id = deliberation_id
        self.correlation_id = correlation_id or str(uuid.uuid4())
        self.messages: list[AgentMessage] = []

    def emit_message(
        self,
        sender_agent: str,
        receiver_agent: str,
        message_type: str,
        content: dict[str, Any],
        round_number: int = 0,
        execution_mode: str = "mock",
        model_used: str = "mock",
        latency_ms: int = 0,
    ) -> AgentMessage:
        msg = AgentMessage(
            correlation_id=self.correlation_id,
            deliberation_id=self.deliberation_id,
            project_id=self.project_id,
            round_number=round_number,
            sender_agent=sender_agent,
            receiver_agent=receiver_agent,
            message_type=message_type,
            content_json=json.dumps(content, ensure_ascii=False),
            execution_mode=execution_mode,
            model_used=model_used,
            latency_ms=latency_ms,
        )
        self.session.add(msg)
        self.session.commit()
        self.session.refresh(msg)
        self.messages.append(msg)
        return msg

    async def request_agent_turn(
        self,
        sender_agent: str,
        receiver_agent: str,
        message_type: str,
        prompt: str,
        mock_fn: Callable[[], dict[str, Any]],
        round_number: int = 0,
        system_prompt: str = "You are a specialized Agile AI Agent communicating with peer agents. Respond ONLY with valid JSON.",
    ) -> tuple[LLMCallResult, AgentMessage]:
        """Runs a single agent turn via LLM provider (or offline fallback) and records the A2A message."""
        llm_res = await generate_json_for_agent(
            session=self.session,
            agent_type=sender_agent,
            prompt=prompt,
            mock_fn=mock_fn,
            system_prompt=system_prompt,
        )
        payload = dict(llm_res.data)
        if llm_res.error_reason:
            payload["_fallback_reason"] = llm_res.error_reason

        msg = self.emit_message(
            sender_agent=sender_agent,
            receiver_agent=receiver_agent,
            message_type=message_type,
            content=payload,
            round_number=round_number,
            execution_mode=llm_res.execution_mode,
            model_used=llm_res.model_used,
            latency_ms=llm_res.latency_ms,
        )
        return llm_res, msg

    def attach_deliberation(self, deliberation_id: int) -> None:
        self.deliberation_id = deliberation_id
        for msg in self.messages:
            msg.deliberation_id = deliberation_id
            self.session.add(msg)
        self.session.commit()


DEFAULT_PIPELINE_STEPS = ["requirement", "planning", "task", "assignment", "risk"]


def _summarize_step_output(agent_type: str, envelope: dict[str, Any]) -> str:
    if agent_type == "requirement":
        analysis = envelope.get("analysis", {})
        return f"Đã phân tích yêu cầu ({analysis.get('estimated_complexity', 'N/A')}, priority {analysis.get('priority_score', 'N/A')})."
    if agent_type == "planning":
        return f"Ước lượng {envelope.get('story_points', 3)} SP: {envelope.get('rationale', '')[:120]}"
    if agent_type == "task":
        tasks = envelope.get("tasks", [])
        return f"Phân rã thành {len(tasks)} subtasks (chế độ {envelope.get('governance', {}).get('mode', 'HOTL')})."
    if agent_type == "assignment":
        assigns = envelope.get("assignments", [])
        return f"Đề xuất phân công {len(assigns)} tasks cân bằng workload."
    if agent_type == "risk":
        risks = envelope.get("risks", [])
        return f"Phát hiện {len(risks)} rủi ro tiềm ẩn (governance {envelope.get('governance', {}).get('mode', 'HOTL')})."
    return f"Hoàn tất bước {agent_type}."


async def run_handoff_pipeline(
    session: Session,
    user_story: str,
    project_id: int,
    user_id: Optional[int],
    steps: Optional[list[str]] = None,
    task_ids: Optional[list[int]] = None,
) -> dict[str, Any]:
    """
    Runs a sequential Agent-to-Agent handoff pipeline:
    requirement -> planning -> task -> assignment -> risk
    Each agent receives structured context handed off by the previous agent.
    """
    from . import ai_service
    from ..models import Task

    allowed = {"requirement", "planning", "task", "assignment", "risk"}
    pipeline = [s for s in (steps or DEFAULT_PIPELINE_STEPS) if s in allowed]
    if not pipeline:
        pipeline = list(DEFAULT_PIPELINE_STEPS)

    bus = AgentBus(session=session, project_id=project_id)
    steps_executed: list[dict[str, Any]] = []
    handoff_context = user_story
    prev_agent = "user"

    for idx, agent_type in enumerate(pipeline, start=1):
        # Emit explicit handoff notification from previous agent -> current agent
        bus.emit_message(
            sender_agent=prev_agent,
            receiver_agent=agent_type,
            message_type="handoff",
            content={
                "step": idx,
                "handoff_summary": handoff_context[:400],
            },
            round_number=0,
            execution_mode="bus",
            model_used="a2a-router",
            latency_ms=0,
        )

        if agent_type == "requirement":
            envelope = await ai_service.analyze_requirement(session, handoff_context, user_id, project_id)
        elif agent_type == "planning":
            envelope = await ai_service.estimate_story_points(session, handoff_context, user_id, project_id)
        elif agent_type == "task":
            envelope = await ai_service.breakdown_story(session, handoff_context, user_id, project_id)
        elif agent_type == "assignment":
            ids = task_ids or [
                t.id
                for t in session.exec(
                    select(Task).where(Task.project_id == project_id, Task.deleted_at.is_(None)).limit(5)
                ).all()
                if t.id is not None
            ]
            envelope = await ai_service.suggest_assignments(session, project_id, ids, user_id)
        elif agent_type == "risk":
            envelope = await ai_service.detect_risks(session, project_id, handoff_context, user_id)
        else:
            continue

        llm_meta = envelope.get("llm_meta", {}) or {}
        exec_mode = llm_meta.get("execution_mode", "mock")
        model_used = llm_meta.get("model_used", "mock")
        latency_ms = int(llm_meta.get("latency_ms", 0))
        summary = _summarize_step_output(agent_type, envelope)

        next_receiver = pipeline[idx] if idx < len(pipeline) else "user"
        bus.emit_message(
            sender_agent=agent_type,
            receiver_agent=next_receiver,
            message_type="proposal",
            content={
                "summary": summary,
                "governance_mode": envelope.get("governance", {}).get("mode"),
                "action_record_id": envelope.get("action_record_id"),
                "fallback_reason": llm_meta.get("error_reason"),
            },
            round_number=0,
            execution_mode=exec_mode,
            model_used=model_used,
            latency_ms=latency_ms,
        )

        steps_executed.append(
            {
                "step": idx,
                "agent_type": agent_type,
                "execution_mode": exec_mode,
                "model_used": model_used,
                "latency_ms": latency_ms,
                "summary": summary,
                "output": envelope,
            }
        )

        # Feed concise summary into next agent's context
        handoff_context = f"{user_story}\n\n[Kết quả từ {agent_type} agent]: {summary}"
        prev_agent = agent_type

    return {
        "correlation_id": bus.correlation_id,
        "project_id": project_id,
        "steps_executed": steps_executed,
        "messages": [serialize_message(m) for m in bus.messages],
        "status": "completed",
    }
