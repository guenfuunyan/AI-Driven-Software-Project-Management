import os
import asyncio
import hashlib
import json
from datetime import datetime
from typing import Any

import httpx
from sqlmodel import Session, select

from ..models import ExternalIntegration


_sent_event_fingerprints: set[str] = set()
_connector_locks: dict[str, asyncio.Lock] = {}


def _event_fingerprint(integration: ExternalIntegration, event_type: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "integration_id": integration.id,
            "provider": integration.provider,
            "project_key": integration.project_key,
            "event_type": event_type,
            "payload": payload,
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_transient_status(status_code: int) -> bool:
    return status_code == 408 or status_code == 429 or status_code >= 500


async def _retry_sleep(attempt: int) -> None:
    await asyncio.sleep(0.1 * (2 ** attempt))


async def push_event_to_integration(
    session: Session,
    integration: ExternalIntegration,
    event_type: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Unified adapter for Jira / Asana / Trello.
    Defaults to safe offline dry-run mode when dry_run_mode=True or env token is missing.
    """
    token = os.getenv(integration.api_token_env, "") if integration.api_token_env else ""
    now = datetime.utcnow()
    fingerprint = _event_fingerprint(integration, event_type, payload)
    lock_key = f"{integration.id}:{integration.provider}:{integration.project_key}"
    lock = _connector_locks.setdefault(lock_key, asyncio.Lock())

    async with lock:
        if fingerprint in _sent_event_fingerprints:
            return {
                "provider": integration.provider,
                "mode": "dry_run" if integration.dry_run_mode else "live",
                "event_type": event_type,
                "project_key": integration.project_key,
                "status": "duplicate",
                "fingerprint": fingerprint,
            }

        if integration.dry_run_mode or not token or not integration.base_url:
            integration.last_sync_status = f"dry_run:{event_type}"
            integration.last_synced_at = now
            session.add(integration)
            session.commit()
            _sent_event_fingerprints.add(fingerprint)
            return {
                "provider": integration.provider,
                "mode": "dry_run",
                "event_type": event_type,
                "project_key": integration.project_key,
                "status": "simulated_ok",
                "payload_preview": payload,
                "fingerprint": fingerprint,
            }

        idempotency_key = fingerprint
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if integration.provider == "jira":
                    url = f"{integration.base_url.rstrip('/')}/rest/api/3/issue"
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "Idempotency-Key": idempotency_key,
                        "X-Atlassian-Request-ID": idempotency_key,
                    }
                    request_kwargs = {
                        "headers": headers,
                        "json": {
                            "fields": {
                                "project": {"key": integration.project_key},
                                "summary": payload.get("title", f"AI PM Event: {event_type}"),
                                "description": payload.get("description", ""),
                                "issuetype": {"name": "Task"},
                            }
                        },
                    }
                elif integration.provider == "asana":
                    url = f"{integration.base_url.rstrip('/')}/tasks"
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "Idempotency-Key": idempotency_key,
                    }
                    request_kwargs = {
                        "headers": headers,
                        "json": {
                            "data": {
                                "projects": [integration.project_key],
                                "name": payload.get("title", f"AI PM Event: {event_type}"),
                                "notes": payload.get("description", ""),
                            }
                        },
                    }
                elif integration.provider == "trello":
                    url = f"{integration.base_url.rstrip('/')}/1/cards"
                    request_kwargs = {
                        "headers": {"Idempotency-Key": idempotency_key},
                        "params": {"token": token, "idList": integration.project_key},
                        "json": {
                            "name": payload.get("title", f"AI PM Event: {event_type}"),
                            "desc": payload.get("description", ""),
                        },
                    }
                else:
                    return {"provider": integration.provider, "status": "unsupported"}

                resp: httpx.Response | None = None
                last_error: str | None = None
                for attempt in range(3):
                    try:
                        resp = await client.post(url, **request_kwargs)
                        if 200 <= resp.status_code < 300:
                            break
                        last_error = f"http_{resp.status_code}"
                        if not _is_transient_status(resp.status_code) or attempt == 2:
                            break
                    except httpx.HTTPError as exc:
                        last_error = str(exc)
                        if attempt == 2:
                            break
                    await _retry_sleep(attempt)

                if resp is not None and 200 <= resp.status_code < 300:
                    integration.last_sync_status = f"synced:{event_type}"
                    integration.last_synced_at = now
                    session.add(integration)
                    session.commit()
                    _sent_event_fingerprints.add(fingerprint)
                    return {
                        "provider": integration.provider,
                        "mode": "live",
                        "status": "ok",
                        "http_status": resp.status_code,
                        "fingerprint": fingerprint,
                    }

                status = resp.status_code if resp is not None else last_error
                integration.last_sync_status = f"http_{status}:{event_type}" if isinstance(status, int) else f"error:{str(status)[:80]}"
                integration.last_synced_at = now
                session.add(integration)
                session.commit()
                return {
                    "provider": integration.provider,
                    "mode": "live",
                    "status": "error",
                    "http_status": status if isinstance(status, int) else None,
                    "error": last_error,
                    "fingerprint": fingerprint,
                }
        except httpx.HTTPError as exc:
            integration.last_sync_status = f"error:{str(exc)[:80]}"
            integration.last_synced_at = now
            session.add(integration)
            session.commit()
            return {
                "provider": integration.provider,
                "mode": "live",
                "status": "error",
                "error": str(exc),
                "fingerprint": fingerprint,
            }


async def broadcast_event_to_project_integrations(
    session: Session,
    project_id: int,
    event_type: str,
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    integrations = session.exec(
        select(ExternalIntegration).where(
            ExternalIntegration.project_id == project_id,
            ExternalIntegration.is_enabled == True,
        )
    ).all()
    results = []
    for integ in integrations:
        results.append(await push_event_to_integration(session, integ, event_type, payload))
    return results
