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
class ModelItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    hint: Optional[str] = Field(default=None, max_length=256)
    name: Optional[str] = Field(default=None, max_length=128)
    description: Optional[str] = Field(default=None, max_length=512)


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
    """Return settings visibility based on identity permissions."""
    return SettingsService.get_settings(db, current_user)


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
    return SettingsService.upsert_admin_settings(db, "global", data)

# Resolve the forward reference in SecurityConfig (PermissionEntry is defined
# immediately below). This must run after the class block is parsed.
SecurityConfig.model_rebuild()
