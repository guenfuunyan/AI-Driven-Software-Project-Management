import json
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlmodel import Session, select

from ..core.dependencies import get_current_user, require_permission
from ..db import get_session
from ..models import AutonomousWorkflowRun, ChangeRequest, ExternalIntegration
from ..schemas import (
    ChangeRequestCreate,
    ChangeRequestDecision,
    ChangeRequestRead,
    DelayMonitorRequest,
    ExternalIntegrationRead,
    ExternalIntegrationUpsert,
    AutonomousWorkflowRunRead,
)
from ..services import autonomous_pm, rag_engine
from ..services.workflow_state import (
    checkpoint_workflow_run,
    complete_workflow_run,
    create_workflow_run,
    fail_workflow_run,
)
from ..services.workflow_stages import resume_from

router = APIRouter(prefix="/autonomous-pm", tags=["autonomous-pm"])


@router.get("/rag/search")
def rag_search(
    project_id: int = Query(...),
    q: str = Query(..., min_length=1),
    top_k: int = Query(default=5, ge=1, le=20),
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, Any]:
    """Retrieves relevant stories, tasks, risks, comments & deliberations via local TF-IDF RAG."""
    results = rag_engine.retrieve_project_context(session, project_id, q, top_k=top_k)
    return {"project_id": project_id, "query": q, "results": results}


@router.post("/monitor/run")
async def run_delay_monitor(
    req: DelayMonitorRequest,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    """Executes autonomous delay risk scan, auto-notification (HOOL), and reassignment proposal (HOTL/HITL)."""
    run = create_workflow_run(
        session,
        project_id=req.project_id,
        chain_type="delay_monitor",
        input_payload={"project_id": req.project_id, "auto_notify": req.auto_notify, "delay_threshold": req.delay_threshold},
        user_id=user.id,
    )
    try:
        checkpoint_workflow_run(session, run, step="risk_scan")
        result = await autonomous_pm.run_delay_monitor_chain(
            session=session,
            project_id=req.project_id,
            triggered_by_user_id=user.id,
            auto_notify=req.auto_notify,
            delay_threshold=req.delay_threshold,
        )
        complete_workflow_run(session, run, result)
        return result
    except ValueError as exc:
        fail_workflow_run(session, run, exc)
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        fail_workflow_run(session, run, exc)
        raise


@router.post("/change-requests")
async def submit_change_request(
    req: ChangeRequestCreate,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    """Evaluates a Change Request using local RAG + ML impact model + LLM reasoning."""
    run = create_workflow_run(
        session,
        project_id=req.project_id,
        chain_type="change_request",
        input_payload=req.dict(),
        user_id=user.id,
    )
    try:
        checkpoint_workflow_run(session, run, step="rag_and_impact")
        result = await autonomous_pm.run_change_request_workflow(
            session=session,
            run=run,
            title=req.title,
            description=req.description,
            estimated_hours=req.estimated_hours,
            requested_budget_delta=req.requested_budget_delta,
            sprint_id=req.sprint_id,
            requested_by_user_id=user.id,
        )
        return result
    except ValueError as exc:
        fail_workflow_run(session, run, exc)
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        fail_workflow_run(session, run, exc)
        raise


@router.get("/change-requests", response_model=list[ChangeRequestRead])
def list_change_requests(
    project_id: Optional[int] = None,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
):
    stmt = select(ChangeRequest)
    if project_id is not None:
        stmt = stmt.where(ChangeRequest.project_id == project_id)
    stmt = stmt.order_by(desc(ChangeRequest.created_at))
    return session.exec(stmt).all()


@router.post("/change-requests/{cr_id}/decide")
async def decide_change_request(
    cr_id: int,
    req: ChangeRequestDecision,
    session: Session = Depends(get_session),
    user=Depends(require_permission("project:write")),
) -> dict[str, Any]:
    try:
        return await autonomous_pm.decide_change_request(
            session=session,
            cr_id=cr_id,
            decision=req.decision,
            selected_option=req.selected_option,
            notes=req.notes,
            user_id=user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/workflows", response_model=list[AutonomousWorkflowRunRead])
def list_workflows(
    project_id: Optional[int] = None,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
):
    stmt = select(AutonomousWorkflowRun)
    if project_id is not None:
        stmt = stmt.where(AutonomousWorkflowRun.project_id == project_id)
    stmt = stmt.order_by(desc(AutonomousWorkflowRun.created_at))
    return session.exec(stmt).all()


@router.get("/workflows/{run_id}", response_model=AutonomousWorkflowRunRead)
def get_workflow(
    run_id: int,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
):
    run = session.get(AutonomousWorkflowRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Không tìm thấy workflow run.")
    return run


@router.post("/workflows/{run_id}/resume")
async def resume_workflow(
    run_id: int,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    run = session.get(AutonomousWorkflowRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Không tìm thấy workflow run.")
    if run.status not in ("failed", "paused"):
        raise HTTPException(status_code=409, detail="Chỉ có thể resume workflow failed hoặc paused.")

    payload = json.loads(run.input_json or "{}")
    checkpoint = json.loads(run.checkpoint_json or "{}")
    resume_stage = resume_from(checkpoint.get("stages", []))
    run.status = "running"
    run.current_step = f"resume:{resume_stage}"
    run.error_json = None
    run.updated_at = datetime.utcnow()
    session.add(run)
    session.commit()
    session.refresh(run)

    try:
        if run.chain_type == "delay_monitor":
            checkpoint_workflow_run(session, run, step="resume_risk_scan")
            result = await autonomous_pm.run_delay_monitor_chain(
                session=session,
                project_id=run.project_id,
                triggered_by_user_id=user.id,
                auto_notify=payload.get("auto_notify", True),
                delay_threshold=payload.get("delay_threshold", 0.50),
            )
        elif run.chain_type == "change_request":
            checkpoint_workflow_run(session, run, step="resume_rag_and_impact")
            result = await autonomous_pm.run_change_request_workflow(
                session=session,
                run=run,
                title=payload["title"],
                description=payload["description"],
                estimated_hours=payload.get("estimated_hours", 16.0),
                requested_budget_delta=payload.get("requested_budget_delta", 0.0),
                sprint_id=payload.get("sprint_id"),
                requested_by_user_id=user.id,
            )
        else:
            raise HTTPException(status_code=400, detail=f"Chain chưa hỗ trợ resume: {run.chain_type}")
        if run.chain_type != "change_request":
            complete_workflow_run(session, run, result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        fail_workflow_run(session, run, exc)
        raise


@router.get("/integrations", response_model=list[ExternalIntegrationRead])
def list_integrations(
    project_id: Optional[int] = None,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
):
    stmt = select(ExternalIntegration)
    if project_id is not None:
        stmt = stmt.where(ExternalIntegration.project_id == project_id)
    return session.exec(stmt).all()


@router.post("/integrations", response_model=ExternalIntegrationRead)
def upsert_integration(
    req: ExternalIntegrationUpsert,
    session: Session = Depends(get_session),
    user=Depends(require_permission("project:write")),
):
    if req.provider not in ("jira", "asana", "trello"):
        raise HTTPException(status_code=400, detail="provider phải là 'jira', 'asana' hoặc 'trello'.")

    existing = session.exec(
        select(ExternalIntegration).where(
            ExternalIntegration.project_id == req.project_id,
            ExternalIntegration.provider == req.provider,
        )
    ).first()
    if existing:
        existing.base_url = req.base_url
        existing.project_key = req.project_key
        existing.api_token_env = req.api_token_env
        existing.is_enabled = req.is_enabled
        existing.dry_run_mode = req.dry_run_mode
        existing.updated_at = datetime.utcnow()
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    integ = ExternalIntegration(
        project_id=req.project_id,
        provider=req.provider,
        base_url=req.base_url,
        project_key=req.project_key,
        api_token_env=req.api_token_env,
        is_enabled=req.is_enabled,
        dry_run_mode=req.dry_run_mode,
    )
    session.add(integ)
    session.commit()
    session.refresh(integ)
    return integ
