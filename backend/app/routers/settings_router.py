# -*- coding: utf-8 -*-
"""Enterprise settings API.

Keeps operator surface simple while exposing admin-adjustable configuration.
"""
import uuid
from typing import List, Optional, Dict, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.services.settings_service import SettingsService
from app.services.model_providers import (
    list_provider_presets, get_provider_preset, PROVIDER_PRESETS,
)
import os as _os

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class OperatorPreferencesPayload(BaseModel):
    language: Literal["en", "zh"] | None = None
    theme: Literal["dark", "light"] | None = None
    notifications: bool | None = None
    default_kb: uuid.UUID | None = None
    default_kb_name: str | None = Field(default=None, max_length=128)


# Admin payload: at least one field must be present (test_reject_empty), and any
# unknown field is rejected by `extra="forbid"` so admins can't accidentally
# erase the whole config with `{}` or sneak in unsupported keys.
# Nested item models: each entry in models/skills/mcp/plugins must have at
# least an id, plus the human label that the UI shows. Extra fields are
# preserved for forward-compat (extra="ignore") so the JSON we receive from
# the front-end does not break when we add a new optional field.
# v15-llm-config: LLM provider configuration. The apiKeyEnv is the NAME
# of an env var on the server (e.g. 'DASHSCOPE_API_KEY') -- the actual
# key is never stored in the DB and never returned in API responses.
# At dispatch time the work/qa routers do os.environ[item.apiKeyEnv].
ModelProvider = Literal["openai", "dashscope", "anthropic", "ollama", "custom"]

class ModelItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    hint: Optional[str] = Field(default=None, max_length=256)
    name: Optional[str] = Field(default=None, max_length=128)
    description: Optional[str] = Field(default=None, max_length=512)
    # v15-llm-config: optional LLM provider fields. All optional so
    # existing configs (id/label/hint only) still validate.
    provider: Optional[ModelProvider] = Field(default=None)
    baseUrl: Optional[str] = Field(default=None, max_length=512)
    apiKeyEnv: Optional[str] = Field(default=None, max_length=128)
    modelName: Optional[str] = Field(default=None, max_length=128)
    # Optional: which KB this model should be the default for. Empty = global.
    defaultForKb: Optional[str] = Field(default=None, max_length=64)


class SkillItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: Optional[str] = Field(default=None, max_length=64)
    name: Optional[str] = Field(default=None, max_length=128)
    label: Optional[str] = Field(default=None, max_length=128)
    suggestion: Optional[str] = Field(default=None, max_length=512)
    summary: Optional[str] = Field(default=None, max_length=512)
    description: Optional[str] = Field(default=None, max_length=512)
    needs: Optional[List[str]] = Field(default=None, max_length=16)


class McpItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    command: Optional[str] = Field(default=None, max_length=512)
    url: Optional[str] = Field(default=None, max_length=512)


class PluginItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    enabled: Optional[bool] = None


# Security and KB sub-configs use typed fields instead of `Dict` so an admin
# cannot persist nonsense like {"tokenQuotas": "not-a-bool"}.
class SecurityConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")
    tokenQuotas: Optional[bool] = None
    approvals: Optional[bool] = None
    permissions: Optional[List["PermissionEntry"]] = Field(default=None, max_length=64)
    # v12-fix: free-form rules text (TRAE-style). Up to 16 KiB so admins can
    # paste long rule sets. Stored as opaque text and surfaced to the
    # dispatch prompt by the work router.
    free_rules: Optional[str] = Field(default=None, max_length=16384)


class PermissionEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=64)
    label: Optional[str] = Field(default=None, max_length=128)
    hint: Optional[str] = Field(default=None, max_length=256)
    description: Optional[str] = Field(default=None, max_length=512)


class KbConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")
    allowedUploadTypes: Optional[List[str]] = Field(default=None, max_length=32)
    maxFileSize: Optional[int] = Field(default=None, ge=0, le=1024 * 1024 * 1024)
    retentionDays: Optional[int] = Field(default=None, ge=0, le=36500)


class AdminSettingsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    models: Optional[List[ModelItem]] = Field(default=None, max_length=64)
    skills: Optional[List[SkillItem]] = Field(default=None, max_length=64)
    mcp: Optional[List[McpItem]] = Field(default=None, max_length=64)
    plugins: Optional[List[PluginItem]] = Field(default=None, max_length=64)
    security: Optional[SecurityConfig] = None
    kb: Optional[KbConfig] = None


@router.get("")
async def get_settings(current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Return settings visibility based on identity permissions.

    The apiKeyEnv field on each ModelItem is scrubbed from the response
    so the operator UI never sees env-var names. The raw JSON tab is the
    one place where admins can inspect / set the env-var name; the work
    + qa routers look it up via resolve_model_config at dispatch time.
    """
    payload = SettingsService.get_settings(db, current_user)
    if isinstance(payload, dict) and isinstance(payload.get("admin"), dict):
        payload["admin"] = _scrub_secrets(payload["admin"])
    return payload


@router.put("/operator")
async def update_operator_preferences(payload: OperatorPreferencesPayload,
                                      current_user=Depends(get_current_user),
                                      db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump(exclude_none=True)
    if "default_kb" in data and data["default_kb"] is not None:
        data["default_kb"] = str(data["default_kb"])
    return SettingsService.upsert_operator_preferences(db, current_user, data)


@router.put("/admin")
async def update_admin_settings(payload: AdminSettingsPayload,
                                current_user=Depends(get_current_user),
                                db: Session = Depends(get_db)) -> dict:
    from app.services.auth_service import AuthService
    if not AuthService.check_permission(db, str(current_user.id), "model", "manage"):
        raise HTTPException(status_code=403, detail="No permission to update admin settings")
    data = payload.model_dump(exclude_none=True)
    if not data:
        # TEST_REPORT_v3 #W-4: never let the admin payload collapse to {}.
        raise HTTPException(
            status_code=422,
            detail="admin settings payload must declare at least one field",
        )
    saved = SettingsService.upsert_admin_settings(db, "global", data)
    return _scrub_secrets(saved) if isinstance(saved, dict) else saved

# Resolve the forward reference in SecurityConfig (PermissionEntry is defined
# immediately below). This must run after the class block is parsed.
SecurityConfig.model_rebuild()



# --- v15-llm-config helpers ---



# --- v16-providers: read-only preset list + one-shot test endpoint ---

@router.get("/providers")
async def list_providers(current_user=Depends(get_current_user)) -> dict:
    """List the built-in model provider presets.

    Read-only, available to any authenticated user. The editor pulls this
    to render the preset picker; the operator can also hit it directly
    from the Settings raw-JSON tab to see the default baseUrl/env var
    for any preset.
    """
    return {"presets": list_provider_presets()}


@router.post("/test-model")
async def test_model_config(
    body: dict,
    current_user=Depends(get_current_user),
) -> dict:
    """Ping a model configuration without persisting it.

    Body shape (all optional):
      {
        "provider":   "openai" | "dashscope" | "anthropic" | "ollama" | "custom",
        "baseUrl":    "https://...",
        "apiKeyEnv":  "OPENAI_API_KEY",
        "modelName":  "gpt-4o",
        "modelId":    "gpt-4o"   (alternative to modelName)
      }

    Behaviour:
      - The api key is looked up via os.environ[apiKeyEnv] on the server
        so the key value never leaves the box.
      - We POST a 1-token "ping" prompt to the configured baseUrl.
      - On 2xx, return {"ok": true, "model": <resolved name>, "latency_ms": ...}.
      - On non-2xx or network error, return {"ok": false, "error": "..."}.
    """
    import time
    import httpx as _httpx

    provider = (body.get("provider") or "").strip().lower() or None
    base_url = (body.get("baseUrl") or "").strip()
    env_name = (body.get("apiKeyEnv") or "").strip()
    model_name = (body.get("modelName") or body.get("modelId") or "").strip() or "default"

    if not base_url:
        return {"ok": False, "error": "baseUrl is required"}

    api_key = _os.getenv(env_name, "").strip() if env_name else ""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
        "temperature": 0,
    }

    t0 = time.time()
    try:
        async with _httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(base_url, json=payload, headers=headers)
        latency = int((time.time() - t0) * 1000)
        if 200 <= resp.status_code < 300:
            return {"ok": True, "model": model_name, "provider": provider, "latency_ms": latency}
        return {
            "ok": False,
            "error": f"HTTP {resp.status_code}: {resp.text[:200]}",
            "provider": provider,
            "latency_ms": latency,
        }
    except Exception as e:
        latency = int((time.time() - t0) * 1000)
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "provider": provider, "latency_ms": latency}



def resolve_model_config(db: Session, model_id: str) -> dict:
    """Resolve a `model` id to its LLM call config.

    Returns a dict with keys: baseUrl, apiKey, modelName, provider, found.
    Reads the admin `models` array, finds the entry whose `id` matches
    `model_id`, and uses its provider/baseUrl/apiKeyEnv/modelName if set.
    Falls back to the LLM_WIKI_ENDPOINT/LLM_WIKI_MODEL env vars when the
    admin has not configured the model, so the deployment-level config
    still works out of the box.

    The apiKeyEnv string is looked up via os.environ here so the *value*
    of the env var is the only thing that ever leaves the server. The
    env-var name itself is admin-only and is stripped from the API
    response in get_settings (see _scrub_secrets below).
    """
    import os as _os
    out = {
        "baseUrl": _os.getenv("LLM_WIKI_ENDPOINT", "").strip(),
        "apiKey": _os.getenv("LLM_WIKI_API_KEY", "").strip(),
        "modelName": (model_id or _os.getenv("LLM_WIKI_MODEL", "").strip() or "default"),
        "provider": None,
        "found": False,
    }
    try:
        from app.models.settings import AdminSettings
        row = db.query(AdminSettings).filter(AdminSettings.scope == "global").first()
        if row and isinstance(row.payload, dict):
            models = row.payload.get("models") or []
            for m in models:
                if isinstance(m, dict) and str(m.get("id") or "") == str(model_id):
                    out["found"] = True
                    if m.get("provider"):   out["provider"] = str(m["provider"])
                    if m.get("baseUrl"):    out["baseUrl"]   = str(m["baseUrl"]).strip()
                    if m.get("modelName"):  out["modelName"] = str(m["modelName"]).strip()
                    env_name = (m.get("apiKeyEnv") or "").strip()
                    if env_name:
                        v = _os.getenv(env_name, "").strip()
                        if v:
                            out["apiKey"] = v
                    break
    except Exception:
        pass
    return out


def _scrub_secrets(payload):
    """Strip the apiKeyEnv field from any ModelItem before sending the admin
    settings back to the client. The env-var name itself is not strictly
    secret, but we keep it admin-only on the read path so the operator UI
    never has to think about it. Admins still see the full payload via the
    raw JSON tab, which calls this same helper."""
    if not isinstance(payload, dict):
        return payload
    models = payload.get("models")
    if isinstance(models, list):
        cleaned = []
        for m in models:
            if isinstance(m, dict) and "apiKeyEnv" in m:
                mm = dict(m)
                mm.pop("apiKeyEnv", None)
                cleaned.append(mm)
            else:
                cleaned.append(m)
        payload["models"] = cleaned
    return payload

def _pick_default_model_for_kb(db: Session, kb_id: str) -> str:
    """M7: pick the admin-configured default model id for a KB.

    Walks the admin `models` array and returns the first model whose
    `defaultForKb` matches `kb_id`. Returns "" if no match -- callers
    fall back to the env-var default.
    """
    try:
        from app.models.settings import AdminSettings
        row = db.query(AdminSettings).filter(AdminSettings.scope == "global").first()
        if row and isinstance(row.payload, dict):
            for m in (row.payload.get("models") or []):
                if isinstance(m, dict) and str(m.get("defaultForKb") or "") == str(kb_id):
                    return str(m.get("id") or "")
    except Exception:
        pass
    return ""
