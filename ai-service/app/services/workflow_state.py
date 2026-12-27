import json
from datetime import datetime
from typing import Any

from sqlmodel import Session

from ..models import AutonomousWorkflowRun
from .workflow_stages import stage_manifest


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def create_workflow_run(
    session: Session,
    *,
    project_id: int,
    chain_type: str,
    input_payload: dict[str, Any],
    user_id: int | None,
) -> AutonomousWorkflowRun:
    run = AutonomousWorkflowRun(
        project_id=project_id,
        chain_type=chain_type,
        status="running",
        current_step="started",
        input_json=_json(input_payload),
        checkpoint_json=_json({"stages": stage_manifest(chain_type)}),
        user_id=user_id,
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def checkpoint_workflow_run(
    session: Session,
    run: AutonomousWorkflowRun,
    *,
    step: str,
    checkpoint: dict[str, Any] | None = None,
    status: str = "running",
) -> AutonomousWorkflowRun:
    run.status = status
    run.current_step = step
    if checkpoint is None:
        try:
            existing = json.loads(run.checkpoint_json or "{}")
        except json.JSONDecodeError:
            existing = {}
        existing["current_step"] = step
        run.checkpoint_json = _json(existing)
    else:
        run.checkpoint_json = _json(checkpoint)
    run.updated_at = datetime.utcnow()
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def complete_workflow_run(
    session: Session,
    run: AutonomousWorkflowRun,
    result: dict[str, Any],
) -> AutonomousWorkflowRun:
    run.status = "completed"
    run.current_step = "completed"
    run.result_json = _json(result)
    run.error_json = None
    run.updated_at = datetime.utcnow()
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def fail_workflow_run(
    session: Session,
    run: AutonomousWorkflowRun,
    error: BaseException,
) -> AutonomousWorkflowRun:
    run.status = "failed"
    run.error_json = _json({"type": type(error).__name__, "message": str(error)})
    run.updated_at = datetime.utcnow()
    session.add(run)
    session.commit()
    session.refresh(run)
    return run
