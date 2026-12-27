import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx
from sqlmodel import Session, select

from ..config import get_settings
from ..models import AgentModelProfile, LLMProviderConfig

settings = get_settings()


@dataclass
class LLMCallResult:
    data: dict[str, Any]
    raw_text: str
    execution_mode: str  # "ollama" | "openai_compatible" | "mock" | "fallback_mock"
    model_used: str
    provider_name: str
    latency_ms: int
    error_reason: str | None = None


def parse_json_payload(raw: str) -> dict[str, Any] | None:
    """Robustly extracts a JSON object from LLM output (tolerates markdown fences)."""
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        pass

    clean = re.sub(r"^```(?:json)?\s*", "", text, flags=re.MULTILINE)
    clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE)
    try:
        parsed = json.loads(clean)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except Exception:
            pass
    return None


def _get_provider_for_profile(
    session: Session,
    profile: AgentModelProfile | None,
) -> LLMProviderConfig | None:
    if profile and profile.provider_id:
        provider = session.get(LLMProviderConfig, profile.provider_id)
        if provider and provider.is_enabled:
            return provider
    default_provider = session.exec(
        select(LLMProviderConfig).where(
            LLMProviderConfig.is_default == True,
            LLMProviderConfig.is_enabled == True,
        )
    ).first()
    if default_provider:
        return default_provider
    return session.exec(
        select(LLMProviderConfig).where(LLMProviderConfig.name == settings.default_llm_provider)
    ).first()


async def call_ollama_chat(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    keep_alive: str = "2m",
    timeout_seconds: int = 120,
) -> str:
    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "format": "json",
        "keep_alive": keep_alive,
        "options": {"temperature": temperature},
    }
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        body = resp.json()
        return str(body.get("message", {}).get("content", "") or "")


async def call_openai_compatible_chat(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    api_key: str | None = None,
    temperature: float = 0.2,
    timeout_seconds: int = 120,
) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }
    # Some local OpenAI-compatible servers accept response_format, others reject it; try with it first.
    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        resp = await client.post(url, headers=headers, json={**payload, "response_format": {"type": "json_object"}})
        if resp.status_code == 400:
            resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        body = resp.json()
        choices = body.get("choices") or []
        if not choices:
            return "{}"
        return str(choices[0].get("message", {}).get("content", "") or "")


async def generate_json_for_agent(
    session: Session,
    agent_type: str,
    prompt: str,
    mock_fn: Callable[[], dict[str, Any]],
    system_prompt: str = "You are a specialized Agile AI Agent. Respond ONLY with a valid JSON object.",
    force_mock: bool = False,
) -> LLMCallResult:
    """
    Executes an agent prompt against the configured local/remote LLM provider.
    Preserves offline safety:
    - Uses mock_fn when AI_USE_MOCK=true or force_mock=True.
    - Falls back to mock_fn with execution_mode='fallback_mock' when model is not installed
      or provider is unreachable / returns invalid JSON (after 1 self-repair retry).
    """
    start = time.perf_counter()

    if force_mock or settings.ai_use_mock:
        data = mock_fn()
        raw = json.dumps(data, ensure_ascii=False)
        return LLMCallResult(
            data=data,
            raw_text=raw,
            execution_mode="mock",
            model_used="mock",
            provider_name="mock-local",
            latency_ms=int((time.perf_counter() - start) * 1000),
        )

    profile = session.exec(
        select(AgentModelProfile).where(AgentModelProfile.agent_type == agent_type)
    ).first()
    provider = _get_provider_for_profile(session, profile)

    if not provider or provider.provider_type == "mock":
        data = mock_fn()
        return LLMCallResult(
            data=data,
            raw_text=json.dumps(data, ensure_ascii=False),
            execution_mode="mock",
            model_used="mock",
            provider_name=provider.name if provider else "mock-local",
            latency_ms=int((time.perf_counter() - start) * 1000),
        )

    model_name = profile.model_name if profile else settings.openai_model
    temperature = profile.temperature if profile else 0.2
    keep_alive = profile.keep_alive if profile else settings.local_llm_keep_alive
    timeout_s = provider.timeout_seconds or settings.local_llm_timeout_seconds

    # Local Ollama requires the model to be installed on this machine
    if provider.provider_type == "ollama" and profile and not profile.is_installed:
        if settings.ai_fallback_to_mock:
            data = mock_fn()
            return LLMCallResult(
                data=data,
                raw_text=json.dumps(data, ensure_ascii=False),
                execution_mode="fallback_mock",
                model_used=model_name,
                provider_name=provider.name,
                latency_ms=int((time.perf_counter() - start) * 1000),
                error_reason=f"Model '{model_name}' chưa được cài đặt cho agent '{agent_type}' — đã fallback rule-based.",
            )
        raise RuntimeError(f"Model '{model_name}' is not installed for agent '{agent_type}'.")

    api_key = os.getenv(provider.api_key_env, "") if provider.api_key_env else None
    if provider.api_key_env and "api.openai.com" in provider.base_url and not api_key:
        if settings.ai_fallback_to_mock:
            data = mock_fn()
            return LLMCallResult(
                data=data,
                raw_text=json.dumps(data, ensure_ascii=False),
                execution_mode="fallback_mock",
                model_used=model_name,
                provider_name=provider.name,
                latency_ms=int((time.perf_counter() - start) * 1000),
                error_reason=f"Thiếu biến môi trường '{provider.api_key_env}' — đã fallback rule-based.",
            )
        raise RuntimeError(f"Missing API key env var '{provider.api_key_env}'.")

    last_error: str | None = None
    attempts = [
        prompt,
        f"{prompt}\n\nIMPORTANT: Your previous output was invalid JSON. Output ONLY a single valid JSON object with no markdown fences or extra text.",
    ]
    for attempt_prompt in attempts:
        try:
            if provider.provider_type == "ollama":
                raw = await call_ollama_chat(
                    base_url=provider.base_url,
                    model=model_name,
                    system_prompt=system_prompt,
                    user_prompt=attempt_prompt,
                    temperature=temperature,
                    keep_alive=keep_alive,
                    timeout_seconds=timeout_s,
                )
            elif provider.provider_type == "openai_compatible":
                raw = await call_openai_compatible_chat(
                    base_url=provider.base_url,
                    model=model_name,
                    system_prompt=system_prompt,
                    user_prompt=attempt_prompt,
                    api_key=api_key,
                    temperature=temperature,
                    timeout_seconds=timeout_s,
                )
            else:
                raw = ""

            parsed = parse_json_payload(raw)
            if parsed is not None:
                return LLMCallResult(
                    data=parsed,
                    raw_text=json.dumps(parsed, ensure_ascii=False),
                    execution_mode=provider.provider_type,
                    model_used=model_name,
                    provider_name=provider.name,
                    latency_ms=int((time.perf_counter() - start) * 1000),
                )
            last_error = "Model trả về JSON không hợp lệ."
        except Exception as exc:
            last_error = str(exc)
            # Network/connection failure won't benefit from a JSON retry
            break

    if settings.ai_fallback_to_mock:
        data = mock_fn()
        return LLMCallResult(
            data=data,
            raw_text=json.dumps(data, ensure_ascii=False),
            execution_mode="fallback_mock",
            model_used=model_name,
            provider_name=provider.name,
            latency_ms=int((time.perf_counter() - start) * 1000),
            error_reason=f"Provider '{provider.name}' lỗi ({last_error}) — đã fallback rule-based.",
        )

    raise RuntimeError(f"LLM call failed for agent '{agent_type}': {last_error}")
