from typing import Iterable


WORKFLOW_STAGES = {
    "delay_monitor": ("perceive", "analyze", "notify", "propose", "sync"),
    "change_request": ("retrieve", "forecast", "synthesize", "persist", "notify"),
}


def stage_manifest(chain_type: str) -> list[dict[str, str]]:
    stages = WORKFLOW_STAGES.get(chain_type)
    if stages is None:
        raise ValueError(f"Không hỗ trợ workflow chain: {chain_type}")
    return [{"name": stage, "status": "pending"} for stage in stages]


def resume_from(stage_manifest: Iterable[dict[str, str]]) -> str:
    stages = list(stage_manifest)
    for stage in stages:
        if stage.get("status") != "completed":
            return str(stage["name"])
    return "completed"


def mark_stage(
    stage_manifest: Iterable[dict[str, str]],
    stage_name: str,
    status: str,
) -> list[dict[str, str]]:
    updated = [dict(stage) for stage in stage_manifest]
    for stage in updated:
        if stage["name"] == stage_name:
            stage["status"] = status
            return updated
    raise ValueError(f"Không tìm thấy stage: {stage_name}")
