import json
from datetime import datetime
from typing import Any, Optional

from sqlmodel import Session, select

from ..models import (
    AgentActionRecord,
    AutonomousWorkflowRun,
    ChangeRequest,
    Project,
    Sprint,
    Task,
    User,
)
from .agent_bus import AgentBus, serialize_message
from .ai_service import _record_usage
from .crud import create_notification
from .external_connectors import broadcast_event_to_project_integrations
from .ml_predictor import (
    find_best_reassignment_candidate,
    predict_change_request_impact,
    predict_task_delay_risk,
)
from .rag_engine import retrieve_project_context
from .policy_engine import evaluate_governance
from .workflow_state import checkpoint_workflow_run, complete_workflow_run
from .workflow_stages import mark_stage, stage_manifest


def _count_active_tasks_by_user(session: Session, project_id: int) -> dict[int, int]:
    tasks = session.exec(
        select(Task).where(
            Task.project_id == project_id,
            Task.status != "done",
            Task.deleted_at.is_(None),
        )
    ).all()
    counts: dict[int, int] = {}
    for t in tasks:
        if t.assignee_id is not None:
            counts[t.assignee_id] = counts.get(t.assignee_id, 0) + 1
    return counts


async def run_delay_monitor_chain(
    session: Session,
    project_id: int,
    triggered_by_user_id: Optional[int],
    auto_notify: bool = True,
    delay_threshold: float = 0.50,
) -> dict[str, Any]:
    """
    Autonomous Action Chain:
      1. Perceive open tasks & sprint timeline
      2. ML Predict delay probability for every open task
      3. RAG Retrieve related blockers (risks / comments / stories)
      4. LLM Reason executive summary (with offline fallback)
      5. Act:
         - HOOL: Automatically send Notification to assignee for delayed/at-risk tasks
         - HOTL/HITL: Propose reassignment to least-loaded developer via AgentActionRecord
           (supports PM Approve + Rollback!)
         - Sync summary to configured Jira/Asana/Trello connectors (dry-run safe)
    """
    project = session.get(Project, project_id)
    if not project or project.deleted_at:
        raise ValueError(f"Không tìm thấy dự án ID={project_id}")

    bus = AgentBus(session=session, project_id=project_id)
    open_tasks = session.exec(
        select(Task).where(
            Task.project_id == project_id,
            Task.status != "done",
            Task.deleted_at.is_(None),
        )
    ).all()
    sprint_map = {
        s.id: s
        for s in session.exec(select(Sprint).where(Sprint.project_id == project_id)).all()
        if s.id is not None
    }
    user_load = _count_active_tasks_by_user(session, project_id)

    flagged: list[dict[str, Any]] = []
    for task in open_tasks:
        sprint = sprint_map.get(task.sprint_id) if task.sprint_id else None
        active_cnt = user_load.get(task.assignee_id, 0) if task.assignee_id else 0
        pred = predict_task_delay_risk(task, sprint, active_cnt)
        if pred["delay_probability"] >= delay_threshold:
            flagged.append(pred)

    flagged.sort(key=lambda x: x["delay_probability"], reverse=True)

    # Emit Risk Analyzer scan message
    bus.emit_message(
        sender_agent="risk",
        receiver_agent="assignment",
        message_type="proposal",
        content={
            "summary": f"Quét ML {len(open_tasks)} task mở trong '{project.name}': phát hiện {len(flagged)} task nguy cơ trễ hạn (ngưỡng >= {int(delay_threshold * 100)}%).",
            "flagged_count": len(flagged),
        },
        round_number=1,
        execution_mode="ml_local",
        model_used="delay-risk-scorer-v1",
        latency_ms=2,
    )

    notifications_sent: list[dict[str, Any]] = []
    reassignment_proposals: list[dict[str, Any]] = []
    rag_hits: list[dict[str, Any]] = []

    for item in flagged[:5]:
        task_id = item["task_id"]
        assignee_id = item["assignee_id"]

        # Retrieve contextual blockers via local RAG
        related = retrieve_project_context(session, project_id, item["title"], top_k=2)
        item["rag_context"] = related
        rag_hits.extend(related)

        # Action 1 (HOOL): Automatically notify the responsible developer
        recipient_id = assignee_id or project.owner_id or triggered_by_user_id
        if auto_notify and recipient_id:
            reason_text = "; ".join(item["reasons"][:2])
            notif = create_notification(
                session=session,
                user_id=recipient_id,
                title=f"[AI PM Alert] Task #{task_id} có nguy cơ trễ ({int(item['delay_probability'] * 100)}%)",
                message=f"'{item['title']}' — Lý do: {reason_text}. Hệ thống đang chuẩn bị phương án cân bằng nguồn lực.",
                link="/tasks",
            )
            notifications_sent.append(
                {
                    "notification_id": notif.id,
                    "user_id": recipient_id,
                    "task_id": task_id,
                    "task_title": item["title"],
                    "governance_mode": "HOOL",
                }
            )

        # Action 2 (HOTL/HITL): Find best available teammate & create reassignment Action Record
        candidate = find_best_reassignment_candidate(session, project_id, excluded_user_id=assignee_id)
        if candidate:
            risk_score = float(item["delay_probability"])
            automation = 0.65
            est_cost = 0.15
            gov_mode = evaluate_governance(automation, risk_score, est_cost).mode
            old_user = session.get(User, assignee_id) if assignee_id else None
            action = AgentActionRecord(
                project_id=project_id,
                user_id=triggered_by_user_id,
                agent_type="assignment",
                action_type="assign_tasks",
                title=f"Chuyển Task #{task_id} sang {candidate['full_name']}",
                description=(
                    f"Task '{item['title']}' có xác suất trễ {int(risk_score * 100)}% "
                    f"(đang giao cho {old_user.full_name if old_user else 'chưa phân công'}). "
                    f"{candidate['rationale']}"
                ),
                governance_mode=gov_mode,
                status="pending",
                action_payload=json.dumps(
                    {
                        "assignments": [
                            {
                                "task_id": task_id,
                                "assignee_id": candidate["user_id"],
                                "reason": candidate["rationale"],
                            }
                        ],
                        "project_id": project_id,
                    },
                    ensure_ascii=False,
                ),
            )
            session.add(action)
            session.commit()
            session.refresh(action)

            reassignment_proposals.append(
                {
                    "action_record_id": action.id,
                    "task_id": task_id,
                    "task_title": item["title"],
                    "from_user_id": assignee_id,
                    "from_user_name": old_user.full_name if old_user else "Chưa phân công",
                    "to_user": candidate,
                    "delay_probability": risk_score,
                    "governance_mode": gov_mode,
                    "status": action.status,
                }
            )

    # LLM executive synthesis (falls back cleanly offline)
    prompt_summary = (
        f"Summarize autonomous PM delay intervention for project '{project.name}'. "
        f"Open tasks: {len(open_tasks)}, Flagged: {len(flagged)}, "
        f"Notifications sent: {len(notifications_sent)}, Reassignment proposals: {len(reassignment_proposals)}. "
        f"Top tasks: {json.dumps([{'title': f['title'], 'prob': f['delay_probability'], 'reasons': f['reasons']} for f in flagged[:3]], ensure_ascii=False)}. "
        "Respond ONLY with JSON: {\"summary\": \"Vietnamese executive summary\", \"next_steps\": [\"step 1\", \"step 2\"]}"
    )

    llm_res, _msg = await bus.request_agent_turn(
        sender_agent="arbitration_agent",
        receiver_agent="user",
        message_type="consensus",
        prompt=prompt_summary,
        mock_fn=lambda: {
            "summary": (
                f"Đã quét {len(open_tasks)} task mở trong '{project.name}': phát hiện {len(flagged)} task nguy cơ trễ hạn. "
                f"AI đã tự động gửi {len(notifications_sent)} thông báo cảnh báo (HOOL) và tạo {len(reassignment_proposals)} "
                "đề xuất chuyển giao nguồn lực (HOTL/HITL) chờ PM phê duyệt."
                if flagged
                else f"Dự án '{project.name}' đang ổn định: không có task nào vượt ngưỡng nguy cơ trễ {int(delay_threshold * 100)}%."
            ),
            "next_steps": [
                "Rà soát các đề xuất chuyển giao công việc và nhấn Phê duyệt nếu đồng ý.",
                "Kiểm tra phản hồi từ thành viên đã nhận cảnh báo tự động.",
            ]
            if flagged
            else ["Tiếp tục duy trì vận tốc Sprint hiện tại."],
        },
        round_number=2,
    )

    # Push summary event to external PM integrations (dry-run by default)
    sync_results = []
    if flagged:
        sync_results = await broadcast_event_to_project_integrations(
            session=session,
            project_id=project_id,
            event_type="delay_monitor_alert",
            payload={
                "title": f"[AI PM] {len(flagged)} task nguy cơ trễ tại {project.name}",
                "description": str(llm_res.data.get("summary", "")),
            },
        )

    _record_usage(
        session=session,
        agent_name="Autonomous PM Delay Monitor",
        prompt=prompt_summary,
        response=llm_res.raw_text,
        user_id=triggered_by_user_id,
        project_id=project_id,
        model_label=f"{llm_res.execution_mode}:{llm_res.model_used}" if llm_res.execution_mode != "mock" else "mock",
    )

    return {
        "correlation_id": bus.correlation_id,
        "project_id": project_id,
        "project_name": project.name,
        "total_open_tasks_scanned": len(open_tasks),
        "flagged_tasks": flagged,
        "notifications_sent": notifications_sent,
        "reassignment_proposals": reassignment_proposals,
        "executive_summary": llm_res.data.get("summary", ""),
        "next_steps": llm_res.data.get("next_steps", []),
        "execution_mode": llm_res.execution_mode,
        "model_used": llm_res.model_used,
        "external_sync": sync_results,
        "messages": [serialize_message(m) for m in bus.messages],
    }


def change_request_retrieve_stage(
    session: Session,
    bus: AgentBus,
    project_id: int,
    title: str,
    description: str,
) -> list[dict[str, Any]]:
    rag_context = retrieve_project_context(session, project_id, f"{title} {description}", top_k=5)
    bus.emit_message(
        sender_agent="requirement",
        receiver_agent="forecast",
        message_type="handoff",
        content={
            "summary": f"RAG tìm thấy {len(rag_context)} ngữ cảnh liên quan trong dự án cho Change Request '{title}'.",
            "hits": len(rag_context),
        },
        round_number=1,
        execution_mode="rag_local",
        model_used="tfidf-cosine-v1",
        latency_ms=3,
    )
    return rag_context


def change_request_forecast_stage(
    session: Session,
    bus: AgentBus,
    project_id: int,
    estimated_hours: float,
    requested_budget_delta: float,
) -> tuple[dict[str, Any], str]:
    ml_impact = predict_change_request_impact(
        session=session,
        project_id=project_id,
        estimated_hours=estimated_hours,
        requested_budget_delta=requested_budget_delta,
    )
    risk_score = float(ml_impact["risk_score"])
    sched_days = float(ml_impact["schedule_impact_days"])
    budget_usd = float(ml_impact["budget_impact_usd"])
    bus.emit_message(
        sender_agent="forecast",
        receiver_agent="arbitration_agent",
        message_type="proposal",
        content={
            "summary": (
                f"Dự báo ML: +{sched_days} ngày tiến độ, ~${budget_usd:,.0f} ngân sách, "
                f"xác suất tràn Sprint {int(ml_impact['ml_delay_probability'] * 100)}%, risk {risk_score:.2f}."
            ),
            **ml_impact,
        },
        round_number=1,
        execution_mode="ml_local",
        model_used="impact-regressor-v1",
        latency_ms=2,
    )
    policy_decision = evaluate_governance(
        0.65,
        risk_score,
        0.15,
        budget_impact_usd=budget_usd,
        schedule_impact_days=sched_days,
    )
    return ml_impact, policy_decision.mode


def _change_request_default_options(ml_impact: dict[str, Any]) -> list[dict[str, Any]]:
    sched_days = float(ml_impact["schedule_impact_days"])
    budget_usd = float(ml_impact["budget_impact_usd"])
    return [
        {
            "option_id": "approve_phased",
            "title": "Khuyến nghị: Chấp thuận phân kỳ (MVP trước)",
            "description": f"Triển khai 50% phạm vi cốt lõi trong Sprint hiện tại (+{round(sched_days * 0.5, 1)} ngày, ~${round(budget_usd * 0.5, 0):,.0f}), phần mở rộng chuyển sang Sprint kế.",
            "schedule_days": round(sched_days * 0.5, 1),
            "budget_usd": round(budget_usd * 0.5, 2),
        },
        {
            "option_id": "approve_full",
            "title": "Chấp thuận toàn bộ ngay trong Sprint này",
            "description": f"Đưa toàn bộ Change Request vào ngay (+{sched_days} ngày, ~${budget_usd:,.0f}), nguy cơ tràn Sprint {int(ml_impact['ml_delay_probability'] * 100)}%.",
            "schedule_days": sched_days,
            "budget_usd": budget_usd,
        },
        {
            "option_id": "defer_next_sprint",
            "title": "Hoãn sang Sprint tiếp theo / Từ chối tạm thời",
            "description": "Giữ nguyên cam kết ngân sách & deadline Sprint hiện tại, đưa Change Request vào Product Backlog ưu tiên cao.",
            "schedule_days": 0.0,
            "budget_usd": 0.0,
        },
    ]


async def change_request_synthesize_stage(
    bus: AgentBus,
    title: str,
    description: str,
    rag_context: list[dict[str, Any]],
    ml_impact: dict[str, Any],
    gov_mode: str,
) -> tuple[Any, str, str, list[dict[str, Any]]]:
    risk_score = float(ml_impact["risk_score"])
    sched_days = float(ml_impact["schedule_impact_days"])
    budget_usd = float(ml_impact["budget_impact_usd"])
    default_options = _change_request_default_options(ml_impact)
    llm_prompt = (
        f"Evaluate Change Request '{title}': {description}\n"
        f"ML Impact: {json.dumps(ml_impact, ensure_ascii=False)}\n"
        f"RAG Context: {json.dumps([{'type': r['entity_type'], 'title': r['title']} for r in rag_context], ensure_ascii=False)}\n"
        "Respond ONLY with JSON in Vietnamese: "
        '{"recommendation": "concise PM recommendation", "options": [{"option_id": "...", "title": "...", "description": "...", "schedule_days": float, "budget_usd": float}]}'
    )
    llm_res, _msg = await bus.request_agent_turn(
        sender_agent="arbitration_agent",
        receiver_agent="user",
        message_type="consensus",
        prompt=llm_prompt,
        mock_fn=lambda: {
            "recommendation": (
                f"Với mức tác động ước tính +{sched_days} ngày và ~${budget_usd:,.0f} "
                f"(rủi ro {risk_score:.2f}, quản trị {gov_mode}), khuyến nghị PM chọn "
                "'Chấp thuận phân kỳ (MVP trước)' để cân bằng giá trị nghiệp vụ và bảo vệ deadline Sprint."
                if gov_mode == "HITL"
                else f"Tác động ở mức kiểm soát được (+{sched_days} ngày, ~${budget_usd:,.0f}). Có thể phê duyệt phân kỳ hoặc đưa thẳng vào Sprint Backlog."
            ),
            "options": default_options,
        },
        round_number=2,
    )
    recommendation = str(llm_res.data.get("recommendation") or "")
    options = llm_res.data.get("options") if isinstance(llm_res.data.get("options"), list) and llm_res.data.get("options") else default_options
    return llm_res, llm_prompt, recommendation, options


def change_request_persist_stage(
    session: Session,
    project: Project,
    bus: AgentBus,
    project_id: int,
    sprint_id: Optional[int],
    requested_by_user_id: Optional[int],
    title: str,
    description: str,
    estimated_hours: float,
    requested_budget_delta: float,
    ml_impact: dict[str, Any],
    gov_mode: str,
    recommendation: str,
    options: list[dict[str, Any]],
    rag_context: list[dict[str, Any]],
) -> ChangeRequest:
    cr = ChangeRequest(
        project_id=project_id,
        sprint_id=sprint_id,
        requested_by_user_id=requested_by_user_id,
        title=title,
        description=description,
        estimated_hours=estimated_hours,
        requested_budget_delta=requested_budget_delta,
        schedule_impact_days=float(ml_impact["schedule_impact_days"]),
        budget_impact_usd=float(ml_impact["budget_impact_usd"]),
        ml_delay_probability=float(ml_impact["ml_delay_probability"]),
        risk_score=float(ml_impact["risk_score"]),
        governance_mode=gov_mode,
        status="pending_hitl",
        recommendation=recommendation,
        options_json=json.dumps(options, ensure_ascii=False),
        rag_context_json=json.dumps(rag_context, ensure_ascii=False),
        correlation_id=bus.correlation_id,
    )
    session.add(cr)
    session.commit()
    session.refresh(cr)
    return cr


async def change_request_sync_stage(
    session: Session,
    project: Project,
    project_id: int,
    requested_by_user_id: Optional[int],
    title: str,
    gov_mode: str,
    recommendation: str,
    ml_impact: dict[str, Any],
) -> list[dict[str, Any]]:
    sched_days = float(ml_impact["schedule_impact_days"])
    budget_usd = float(ml_impact["budget_impact_usd"])
    risk_score = float(ml_impact["risk_score"])
    notify_user_id = project.owner_id or requested_by_user_id
    if notify_user_id:
        create_notification(
            session=session,
            user_id=notify_user_id,
            title=f"[Change Request • {gov_mode}] {title}",
            message=f"Tác động ML: +{sched_days} ngày, ~${budget_usd:,.0f} (rủi ro {int(risk_score * 100)}%). Chờ PM phê duyệt.",
            link="/autonomous-pm",
        )
    return await broadcast_event_to_project_integrations(
        session=session,
        project_id=project_id,
        event_type="change_request_evaluated",
        payload={
            "title": f"[Change Request] {title}",
            "description": f"{recommendation} (Schedule: +{sched_days}d, Budget: ${budget_usd:,.0f})",
        },
    )


async def evaluate_change_request_chain(
    session: Session,
    project_id: int,
    title: str,
    description: str,
    estimated_hours: float,
    requested_budget_delta: float,
    sprint_id: Optional[int],
    requested_by_user_id: Optional[int],
) -> dict[str, Any]:
    """
    Autonomous Change Request Impact Chain:
      1. RAG Retrieve similar stories, risks, comments, and past deliberations
      2. ML Predict budget impact (USD), schedule delta (days), spillover probability
      3. LLM Synthesize trade-off options & recommendation for human PM
      4. Enforce HITL/HOTL governance & send Notification to project owner/PM
    """
    project = session.get(Project, project_id)
    if not project or project.deleted_at:
        raise ValueError(f"Không tìm thấy dự án ID={project_id}")

    bus = AgentBus(session=session, project_id=project_id)
    rag_context = change_request_retrieve_stage(session, bus, project_id, title, description)
    ml_impact, gov_mode = change_request_forecast_stage(
        session, bus, project_id, estimated_hours, requested_budget_delta
    )
    llm_res, llm_prompt, recommendation, options = await change_request_synthesize_stage(
        bus, title, description, rag_context, ml_impact, gov_mode
    )
    cr = change_request_persist_stage(
        session,
        project,
        bus,
        project_id,
        sprint_id,
        requested_by_user_id,
        title,
        description,
        estimated_hours,
        requested_budget_delta,
        ml_impact,
        gov_mode,
        recommendation,
        options,
        rag_context,
    )
    sync_results = await change_request_sync_stage(
        session,
        project,
        project_id,
        requested_by_user_id,
        title,
        gov_mode,
        recommendation,
        ml_impact,
    )

    _record_usage(
        session=session,
        agent_name="Autonomous PM Change Request Evaluator",
        prompt=llm_prompt,
        response=llm_res.raw_text,
        user_id=requested_by_user_id,
        project_id=project_id,
        model_label=f"{llm_res.execution_mode}:{llm_res.model_used}" if llm_res.execution_mode != "mock" else "mock",
    )

    return {
        "change_request": cr,
        "ml_impact": ml_impact,
        "rag_context": rag_context,
        "options": options,
        "execution_mode": llm_res.execution_mode,
        "model_used": llm_res.model_used,
        "external_sync": sync_results,
        "messages": [serialize_message(m) for m in bus.messages],
    }


async def run_change_request_workflow(
    session: Session,
    run: AutonomousWorkflowRun,
    *,
    title: str,
    description: str,
    estimated_hours: float,
    requested_budget_delta: float,
    sprint_id: Optional[int],
    requested_by_user_id: Optional[int],
) -> dict[str, Any]:
    project = session.get(Project, run.project_id)
    if not project or project.deleted_at:
        raise ValueError(f"Không tìm thấy dự án ID={run.project_id}")

    try:
        checkpoint = json.loads(run.checkpoint_json or "{}")
    except json.JSONDecodeError:
        checkpoint = {}
    stages = checkpoint.get("stages") or stage_manifest("change_request")
    data = checkpoint.get("data") or {}

    def save(stage_name: str, status: str = "completed") -> None:
        nonlocal stages
        stages = mark_stage(stages, stage_name, status)
        checkpoint_workflow_run(
            session,
            run,
            step=stage_name,
            checkpoint={"stages": stages, "data": data},
        )

    bus = AgentBus(session=session, project_id=run.project_id)

    stage_status = {stage["name"]: stage["status"] for stage in stages}
    rag_context = data.get("rag_context")
    if stage_status.get("retrieve") != "completed":
        rag_context = change_request_retrieve_stage(
            session, bus, run.project_id, title, description
        )
        data["rag_context"] = rag_context
        save("retrieve")

    ml_impact = data.get("ml_impact")
    gov_mode = data.get("gov_mode")
    if stage_status.get("forecast") != "completed":
        ml_impact, gov_mode = change_request_forecast_stage(
            session,
            bus,
            run.project_id,
            estimated_hours,
            requested_budget_delta,
        )
        data["ml_impact"] = ml_impact
        data["gov_mode"] = gov_mode
        save("forecast")

    llm_prompt = data.get("llm_prompt")
    llm_raw = data.get("llm_raw")
    llm_execution_mode = data.get("execution_mode")
    llm_model_used = data.get("model_used")
    recommendation = data.get("recommendation")
    options = data.get("options")
    if stage_status.get("synthesize") != "completed":
        llm_res, llm_prompt, recommendation, options = await change_request_synthesize_stage(
            bus,
            title,
            description,
            rag_context,
            ml_impact,
            gov_mode,
        )
        llm_raw = llm_res.raw_text
        llm_execution_mode = llm_res.execution_mode
        llm_model_used = llm_res.model_used
        data.update(
            {
                "llm_prompt": llm_prompt,
                "llm_raw": llm_raw,
                "execution_mode": llm_execution_mode,
                "model_used": llm_model_used,
                "recommendation": recommendation,
                "options": options,
            }
        )
        save("synthesize")

    cr = None
    cr_id = data.get("change_request_id")
    if stage_status.get("persist") != "completed":
        cr = change_request_persist_stage(
            session,
            project,
            bus,
            run.project_id,
            sprint_id,
            requested_by_user_id,
            title,
            description,
            estimated_hours,
            requested_budget_delta,
            ml_impact,
            gov_mode,
            recommendation,
            options,
            rag_context,
        )
        data["change_request_id"] = cr.id
        save("persist")
    elif cr_id:
        cr = session.get(ChangeRequest, int(cr_id))

    if stage_status.get("notify") != "completed":
        sync_results = await change_request_sync_stage(
            session,
            project,
            run.project_id,
            requested_by_user_id,
            title,
            gov_mode,
            recommendation,
            ml_impact,
        )
        data["external_sync"] = sync_results
        save("notify")
    else:
        sync_results = data.get("external_sync", [])

    if not data.get("usage_recorded") and llm_prompt and llm_raw:
        _record_usage(
            session=session,
            agent_name="Autonomous PM Change Request Evaluator",
            prompt=llm_prompt,
            response=llm_raw,
            user_id=requested_by_user_id,
            project_id=run.project_id,
            model_label=f"{llm_execution_mode}:{llm_model_used}" if llm_execution_mode != "mock" else "mock",
        )
        data["usage_recorded"] = True
        save("notify")

    if cr is None and cr_id:
        cr = session.get(ChangeRequest, int(cr_id))
    cr_payload = (
        {
            "id": cr.id,
            "project_id": cr.project_id,
            "sprint_id": cr.sprint_id,
            "requested_by_user_id": cr.requested_by_user_id,
            "title": cr.title,
            "description": cr.description,
            "estimated_hours": cr.estimated_hours,
            "requested_budget_delta": cr.requested_budget_delta,
            "schedule_impact_days": cr.schedule_impact_days,
            "budget_impact_usd": cr.budget_impact_usd,
            "ml_delay_probability": cr.ml_delay_probability,
            "risk_score": cr.risk_score,
            "governance_mode": cr.governance_mode,
            "status": cr.status,
            "recommendation": cr.recommendation,
            "options_json": cr.options_json,
            "rag_context_json": cr.rag_context_json,
            "correlation_id": cr.correlation_id,
            "decision_notes": cr.decision_notes,
            "decided_by_user_id": cr.decided_by_user_id,
            "created_at": cr.created_at,
            "decided_at": cr.decided_at,
        }
        if cr is not None
        else None
    )
    result = {
        "change_request": cr_payload,
        "ml_impact": ml_impact,
        "rag_context": rag_context,
        "options": options,
        "execution_mode": llm_execution_mode,
        "model_used": llm_model_used,
        "external_sync": sync_results,
        "messages": [serialize_message(m) for m in bus.messages],
    }
    complete_workflow_run(session, run, result)
    return result


async def decide_change_request(
    session: Session,
    cr_id: int,
    decision: str,  # "approved" | "rejected"
    selected_option: Optional[str],
    notes: Optional[str],
    user_id: int,
) -> dict[str, Any]:
    cr = session.get(ChangeRequest, cr_id)
    if not cr:
        raise ValueError(f"Không tìm thấy Change Request ID={cr_id}")
    if decision not in ("approved", "rejected"):
        raise ValueError("decision phải là 'approved' hoặc 'rejected'.")

    cr.status = decision
    cr.decided_by_user_id = user_id
    cr.decided_at = datetime.utcnow()
    cr.decision_notes = f"[{selected_option or 'manual'}] {notes or ''}".strip()
    session.add(cr)
    session.commit()
    session.refresh(cr)

    if cr.requested_by_user_id:
        create_notification(
            session=session,
            user_id=cr.requested_by_user_id,
            title=f"[Change Request đã {('duyệt' if decision == 'approved' else 'từ chối')}] {cr.title}",
            message=cr.decision_notes or "PM đã cập nhật quyết định.",
            link="/autonomous-pm",
        )

    sync_results = await broadcast_event_to_project_integrations(
        session=session,
        project_id=cr.project_id,
        event_type=f"change_request_{decision}",
        payload={
            "title": f"[CR {decision.upper()}] {cr.title}",
            "description": cr.decision_notes or "",
        },
    )

    return {
        "change_request": cr,
        "external_sync": sync_results,
        "message": f"Đã cập nhật Change Request #{cr.id} sang trạng thái '{decision}'.",
    }
