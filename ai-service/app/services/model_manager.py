import ctypes
import json
import os
import platform
import shutil
from datetime import datetime
from typing import Any, AsyncGenerator

import httpx
from sqlmodel import Session, select

from ..config import get_settings
from ..models import AIAgent, AgentModelProfile, LLMProviderConfig, RoleAgentPack

settings = get_settings()


def _detect_total_ram_gb() -> float | None:
    """Best-effort cross-platform total RAM detection using stdlib only."""
    try:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullTotalPhys / (1024 ** 3), 1)
        elif hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            return round((pages * page_size) / (1024 ** 3), 1)
    except Exception:
        return None
    return None


def get_system_specs() -> dict[str, Any]:
    disk = shutil.disk_usage(os.getcwd())
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "cpu_count": os.cpu_count() or 1,
        "total_ram_gb": _detect_total_ram_gb(),
        "disk_total_gb": round(disk.total / (1024 ** 3), 1),
        "disk_free_gb": round(disk.free / (1024 ** 3), 1),
    }


async def probe_provider(provider: LLMProviderConfig) -> dict[str, Any]:
    """Tests connectivity to an Ollama or OpenAI-compatible provider and lists models."""
    if provider.provider_type == "mock":
        return {"online": True, "provider": provider.name, "provider_type": "mock", "models": ["mock"]}

    base = provider.base_url.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            if provider.provider_type == "ollama":
                resp = await client.get(f"{base}/api/tags")
                resp.raise_for_status()
                models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
                return {
                    "online": True,
                    "provider": provider.name,
                    "provider_type": "ollama",
                    "base_url": provider.base_url,
                    "models": models,
                }

            headers: dict[str, str] = {}
            if provider.api_key_env:
                api_key = os.getenv(provider.api_key_env, "")
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                elif "api.openai.com" in base:
                    return {
                        "online": False,
                        "provider": provider.name,
                        "provider_type": "openai_compatible",
                        "base_url": provider.base_url,
                        "models": [],
                        "error": f"Thiếu biến môi trường {provider.api_key_env}",
                    }
            resp = await client.get(f"{base}/models", headers=headers)
            resp.raise_for_status()
            models = [m.get("id", "") for m in resp.json().get("data", []) if m.get("id")]
            return {
                "online": True,
                "provider": provider.name,
                "provider_type": "openai_compatible",
                "base_url": provider.base_url,
                "models": models,
            }
    except Exception as exc:
        return {
            "online": False,
            "provider": provider.name,
            "provider_type": provider.provider_type,
            "base_url": provider.base_url,
            "models": [],
            "error": str(exc),
        }


def _model_matches(target: str, installed_list: list[str]) -> bool:
    if not target:
        return False
    if target in installed_list:
        return True
    # Match Ollama implicit ":latest" tags (e.g. "qwen2.5:3b" vs "qwen2.5:3b-instruct")
    base_target = target.split(":")[0]
    if ":" not in target and any(m.split(":")[0] == base_target for m in installed_list):
        return True
    return False


async def sync_installed_models(session: Session) -> dict[str, list[str]]:
    """Queries enabled providers and updates AgentModelProfile.is_installed flags."""
    providers = session.exec(select(LLMProviderConfig).where(LLMProviderConfig.is_enabled == True)).all()
    provider_models: dict[int, list[str]] = {}
    summary: dict[str, list[str]] = {}

    for p in providers:
        if p.provider_type == "mock":
            continue
        status = await probe_provider(p)
        models = status.get("models", []) if status.get("online") else []
        provider_models[p.id] = models
        summary[p.name] = models

    profiles = session.exec(select(AgentModelProfile)).all()
    now = datetime.utcnow()
    for prof in profiles:
        if prof.provider_id and prof.provider_id in provider_models:
            installed_list = provider_models[prof.provider_id]
            matched = _model_matches(prof.model_name, installed_list)
            # Only flip to ready automatically if provider responded with models; preserve manual state if offline
            provider_obj = session.get(LLMProviderConfig, prof.provider_id)
            if provider_obj and provider_obj.name in summary and len(installed_list) > 0:
                prof.is_installed = matched
                prof.install_status = "ready" if matched else "not_installed"
                prof.download_progress = 100.0 if matched else 0.0
            elif matched:
                prof.is_installed = True
                prof.install_status = "ready"
                prof.download_progress = 100.0
            prof.last_checked_at = now
            session.add(prof)
    session.commit()
    return summary


def list_agent_profiles_with_meta(session: Session) -> list[dict[str, Any]]:
    profiles = session.exec(select(AgentModelProfile).order_by(AgentModelProfile.agent_type)).all()
    providers = {p.id: p for p in session.exec(select(LLMProviderConfig)).all()}
    agents = {a.agent_type: a for a in session.exec(select(AIAgent)).all()}
    result = []
    for prof in profiles:
        prov = providers.get(prof.provider_id) if prof.provider_id else None
        ag = agents.get(prof.agent_type)
        result.append(
            {
                "id": prof.id,
                "agent_type": prof.agent_type,
                "agent_name": ag.name if ag else prof.agent_type,
                "description": ag.description if ag else "",
                "provider_id": prof.provider_id,
                "provider_name": prov.name if prov else None,
                "provider_type": prov.provider_type if prov else None,
                "model_name": prof.model_name,
                "fallback_model_name": prof.fallback_model_name,
                "recommended_ram_gb": prof.recommended_ram_gb,
                "disk_size_gb": prof.disk_size_gb,
                "is_installed": prof.is_installed,
                "install_status": prof.install_status,
                "download_progress": prof.download_progress,
                "last_checked_at": prof.last_checked_at.isoformat() if prof.last_checked_at else None,
                "temperature": prof.temperature,
                "keep_alive": prof.keep_alive,
            }
        )
    return result


def get_role_pack_summary(session: Session, role_name: str) -> dict[str, Any]:
    """
    Returns recommended agents and deduplicated unique local models required for a role.
    Sharing a base model across agents dramatically reduces disk & RAM usage.
    """
    normalized_role = role_name.lower()
    pack_items = session.exec(
        select(RoleAgentPack)
        .where(RoleAgentPack.role_name == normalized_role)
        .order_by(RoleAgentPack.priority_order)
    ).all()

    profiles = {p.agent_type: p for p in session.exec(select(AgentModelProfile)).all()}
    agents = {a.agent_type: a for a in session.exec(select(AIAgent)).all()}
    providers = {p.id: p for p in session.exec(select(LLMProviderConfig)).all()}

    items_out = []
    unique_models: dict[str, dict[str, Any]] = {}
    required_models: set[str] = set()

    for item in pack_items:
        prof = profiles.get(item.agent_type)
        ag = agents.get(item.agent_type)
        prov = providers.get(prof.provider_id) if prof and prof.provider_id else None
        model_name = prof.model_name if prof else "qwen2.5:3b"
        disk_gb = prof.disk_size_gb if prof else 2.0
        ram_gb = prof.recommended_ram_gb if prof else 4.0
        is_installed = prof.is_installed if prof else False

        items_out.append(
            {
                "agent_type": item.agent_type,
                "agent_name": ag.name if ag else item.agent_type,
                "is_required": item.is_required,
                "priority_order": item.priority_order,
                "rationale": item.rationale,
                "model_name": model_name,
                "fallback_model_name": prof.fallback_model_name if prof else None,
                "provider_name": prov.name if prov else None,
                "recommended_ram_gb": ram_gb,
                "disk_size_gb": disk_gb,
                "is_installed": is_installed,
                "install_status": prof.install_status if prof else "not_installed",
                "download_progress": prof.download_progress if prof else 0.0,
            }
        )

        if item.is_required:
            required_models.add(model_name)
        if model_name not in unique_models:
            unique_models[model_name] = {
                "model_name": model_name,
                "disk_size_gb": disk_gb,
                "recommended_ram_gb": ram_gb,
                "is_installed": is_installed,
                "is_required": item.is_required,
                "shared_by_agents": [item.agent_type],
            }
        else:
            unique_models[model_name]["is_required"] = unique_models[model_name]["is_required"] or item.is_required
            unique_models[model_name]["is_installed"] = unique_models[model_name]["is_installed"] and is_installed
            unique_models[model_name]["shared_by_agents"].append(item.agent_type)

    req_model_objs = [m for m in unique_models.values() if m["is_required"]]
    total_disk_gb = round(sum(m["disk_size_gb"] for m in req_model_objs), 1)
    remaining_disk_gb = round(sum(m["disk_size_gb"] for m in req_model_objs if not m["is_installed"]), 1)
    max_ram_gb = max((m["recommended_ram_gb"] for m in req_model_objs), default=0.0)
    installed_count = sum(1 for m in req_model_objs if m["is_installed"])

    return {
        "role": normalized_role,
        "requires_local_models": len(req_model_objs) > 0,
        "agents": items_out,
        "unique_models": list(unique_models.values()),
        "total_required_models": len(req_model_objs),
        "installed_required_models": installed_count,
        "total_required_disk_gb": total_disk_gb,
        "remaining_download_gb": remaining_disk_gb,
        "recommended_ram_gb": max_ram_gb,
        "all_required_ready": installed_count == len(req_model_objs),
    }


async def stream_pull_ollama_model(
    session: Session,
    model_name: str,
    provider_id: int | None = None,
) -> AsyncGenerator[str, None]:
    """Streams Ollama /api/pull progress as SSE data lines and updates DB state."""
    provider = None
    if provider_id:
        provider = session.get(LLMProviderConfig, provider_id)
    if not provider:
        provider = session.exec(
            select(LLMProviderConfig).where(LLMProviderConfig.provider_type == "ollama")
        ).first()

    if not provider:
        yield f"data: {json.dumps({'status': 'error', 'model': model_name, 'message': 'Không tìm thấy provider Ollama.'}, ensure_ascii=False)}\n\n"
        return

    profiles = session.exec(select(AgentModelProfile).where(AgentModelProfile.model_name == model_name)).all()
    for p in profiles:
        p.install_status = "downloading"
        p.download_progress = 0.0
        session.add(p)
    session.commit()

    url = f"{provider.base_url.rstrip('/')}/api/pull"
    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", url, json={"name": model_name, "stream": True}) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except Exception:
                        continue
                    total = chunk.get("total") or 0
                    completed = chunk.get("completed") or 0
                    pct = round((completed / total) * 100, 1) if total > 0 else 0.0
                    status_text = chunk.get("status", "downloading")
                    if status_text == "success":
                        pct = 100.0
                    yield f"data: {json.dumps({'status': status_text, 'model': model_name, 'progress': pct, 'completed': completed, 'total': total}, ensure_ascii=False)}\n\n"

        now = datetime.utcnow()
        for p in profiles:
            p.is_installed = True
            p.install_status = "ready"
            p.download_progress = 100.0
            p.last_checked_at = now
            session.add(p)
        session.commit()
        yield f"data: {json.dumps({'status': 'done', 'model': model_name, 'progress': 100.0}, ensure_ascii=False)}\n\n"
    except Exception as exc:
        for p in profiles:
            p.install_status = "error"
            session.add(p)
        session.commit()
        yield f"data: {json.dumps({'status': 'error', 'model': model_name, 'message': str(exc)}, ensure_ascii=False)}\n\n"


async def delete_ollama_model(session: Session, model_name: str, provider_id: int | None = None) -> dict[str, Any]:
    provider = session.get(LLMProviderConfig, provider_id) if provider_id else None
    if not provider:
        provider = session.exec(
            select(LLMProviderConfig).where(LLMProviderConfig.provider_type == "ollama")
        ).first()
    if not provider:
        raise ValueError("Không tìm thấy provider Ollama.")

    url = f"{provider.base_url.rstrip('/')}/api/delete"
    deleted_remote = False
    remote_error = None
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.request("DELETE", url, json={"name": model_name})
            resp.raise_for_status()
            deleted_remote = True
    except Exception as exc:
        remote_error = str(exc)

    profiles = session.exec(select(AgentModelProfile).where(AgentModelProfile.model_name == model_name)).all()
    for p in profiles:
        p.is_installed = False
        p.install_status = "not_installed"
        p.download_progress = 0.0
        p.last_checked_at = datetime.utcnow()
        session.add(p)
    session.commit()

    return {
        "model_name": model_name,
        "deleted_remote": deleted_remote,
        "profiles_updated": len(profiles),
        "warning": remote_error,
    }
