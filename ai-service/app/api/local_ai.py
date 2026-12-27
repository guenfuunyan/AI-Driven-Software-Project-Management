from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from ..config import get_settings
from ..core.dependencies import get_current_user, require_permission
from ..db import get_session
from ..models import AgentModelProfile, LLMProviderConfig
from ..schemas import (
    AgentModelProfileUpdate,
    LLMProviderRead,
    LLMProviderUpsert,
    ModelPullRequest,
)
from ..services import model_manager

router = APIRouter(prefix="/local-ai", tags=["local-ai"])
settings = get_settings()


@router.get("/status")
async def get_local_ai_status(
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, Any]:
    """Reports system hardware specs, AI mode flags, and live provider reachability."""
    providers = session.exec(select(LLMProviderConfig)).all()
    provider_statuses = []
    for p in providers:
        status = await model_manager.probe_provider(p)
        status["id"] = p.id
        status["is_default"] = p.is_default
        status["is_enabled"] = p.is_enabled
        provider_statuses.append(status)

    return {
        "ai_use_mock": settings.ai_use_mock,
        "ai_fallback_to_mock": settings.ai_fallback_to_mock,
        "default_provider": settings.default_llm_provider,
        "system_specs": model_manager.get_system_specs(),
        "providers": provider_statuses,
        "user_role": user.role,
    }


@router.get("/providers", response_model=list[LLMProviderRead])
def list_providers(
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
):
    return session.exec(select(LLMProviderConfig).order_by(LLMProviderConfig.id)).all()


@router.post("/providers", response_model=LLMProviderRead)
def upsert_provider(
    req: LLMProviderUpsert,
    session: Session = Depends(get_session),
    user=Depends(require_permission("project:write")),
):
    if req.provider_type not in {"ollama", "openai_compatible", "mock"}:
        raise HTTPException(status_code=400, detail="provider_type phải là 'ollama', 'openai_compatible' hoặc 'mock'.")

    existing = session.exec(select(LLMProviderConfig).where(LLMProviderConfig.name == req.name)).first()
    if req.is_default:
        for other in session.exec(select(LLMProviderConfig)).all():
            other.is_default = False
            session.add(other)

    if existing:
        existing.provider_type = req.provider_type
        existing.base_url = req.base_url
        existing.api_key_env = req.api_key_env
        existing.is_default = req.is_default
        existing.is_enabled = req.is_enabled
        existing.timeout_seconds = req.timeout_seconds
        existing.updated_at = datetime.utcnow()
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    provider = LLMProviderConfig(
        name=req.name,
        provider_type=req.provider_type,
        base_url=req.base_url,
        api_key_env=req.api_key_env,
        is_default=req.is_default,
        is_enabled=req.is_enabled,
        timeout_seconds=req.timeout_seconds,
    )
    session.add(provider)
    session.commit()
    session.refresh(provider)
    return provider


@router.post("/providers/{provider_id}/test")
async def test_provider(
    provider_id: int,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, Any]:
    provider = session.get(LLMProviderConfig, provider_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return await model_manager.probe_provider(provider)


@router.post("/sync")
async def sync_models(
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    summary = await model_manager.sync_installed_models(session)
    return {
        "status": "synced",
        "providers_models": summary,
        "agents": model_manager.list_agent_profiles_with_meta(session),
    }


@router.get("/packs/me")
def get_my_role_pack(
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, Any]:
    return model_manager.get_role_pack_summary(session, user.role)


@router.get("/packs/{role_name}")
def get_role_pack(
    role_name: str,
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> dict[str, Any]:
    if role_name.lower() not in {"admin", "pm", "developer", "viewer"}:
        raise HTTPException(status_code=400, detail="Role không hợp lệ.")
    return model_manager.get_role_pack_summary(session, role_name)


@router.get("/agents")
def list_local_agents(
    session: Session = Depends(get_session),
    user=Depends(get_current_user),
) -> list[dict[str, Any]]:
    return model_manager.list_agent_profiles_with_meta(session)


@router.patch("/agents/{agent_type}")
def update_agent_model_profile(
    agent_type: str,
    req: AgentModelProfileUpdate,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    profile = session.exec(
        select(AgentModelProfile).where(AgentModelProfile.agent_type == agent_type)
    ).first()
    if not profile:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy cấu hình cho agent '{agent_type}'.")

    if req.provider_id is not None:
        prov = session.get(LLMProviderConfig, req.provider_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Provider không tồn tại.")
        profile.provider_id = req.provider_id
    if req.model_name is not None:
        profile.model_name = req.model_name.strip()
        profile.is_installed = False
        profile.install_status = "not_installed"
        profile.download_progress = 0.0
    if req.fallback_model_name is not None:
        profile.fallback_model_name = req.fallback_model_name.strip() or None
    if req.temperature is not None:
        profile.temperature = req.temperature
    if req.keep_alive is not None:
        profile.keep_alive = req.keep_alive
    if req.is_installed is not None:
        profile.is_installed = req.is_installed
        profile.install_status = "ready" if req.is_installed else "not_installed"
        profile.download_progress = 100.0 if req.is_installed else 0.0
    profile.last_checked_at = datetime.utcnow()
    session.add(profile)
    session.commit()
    session.refresh(profile)

    for item in model_manager.list_agent_profiles_with_meta(session):
        if item["agent_type"] == agent_type:
            return item
    return {"agent_type": agent_type, "model_name": profile.model_name}


@router.post("/models/pull")
async def pull_model_stream(
    req: ModelPullRequest,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
):
    if not req.model_name.strip():
        raise HTTPException(status_code=400, detail="Tên model không được để trống.")
    return StreamingResponse(
        model_manager.stream_pull_ollama_model(session, req.model_name.strip(), req.provider_id),
        media_type="text/event-stream",
    )


@router.post("/packs/{role_name}/install")
async def install_role_pack_stream(
    role_name: str,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
):
    """Sequentially pulls all missing unique required models for the selected role (SSE)."""
    pack = model_manager.get_role_pack_summary(session, role_name)
    missing_models = [
        m["model_name"] for m in pack["unique_models"] if m["is_required"] and not m["is_installed"]
    ]

    async def event_gen():
        import json

        if not missing_models:
            yield f"data: {json.dumps({'status': 'complete', 'message': 'Tất cả model cần thiết cho role này đã sẵn sàng.'}, ensure_ascii=False)}\n\n"
            return
        for idx, mname in enumerate(missing_models, start=1):
            yield f"data: {json.dumps({'status': 'model_start', 'model': mname, 'index': idx, 'total': len(missing_models)}, ensure_ascii=False)}\n\n"
            async for chunk in model_manager.stream_pull_ollama_model(session, mname):
                yield chunk
        yield f"data: {json.dumps({'status': 'complete', 'models_processed': missing_models}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.delete("/models/{model_name:path}")
async def delete_model(
    model_name: str,
    provider_id: int | None = None,
    session: Session = Depends(get_session),
    user=Depends(require_permission("ai:use")),
) -> dict[str, Any]:
    try:
        return await model_manager.delete_ollama_model(session, model_name, provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
