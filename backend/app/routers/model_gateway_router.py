# -*- coding: utf-8 -*-
"""Model gateway admin router.

Endpoints (all admin-only because they expose detection telemetry):

    GET    /api/v1/gateway/keywords          list configured keywords
    POST   /api/v1/gateway/keywords          create a keyword
    PATCH  /api/v1/gateway/keywords/{id}     update fields
    DELETE /api/v1/gateway/keywords/{id}     delete (and drop detections)
    POST   /api/v1/gateway/keywords/{id}/toggle  flip enabled flag
    GET    /api/v1/gateway/stats             per-keyword aggregates
    GET    /api/v1/gateway/detections        recent detection log
    POST   /api/v1/gateway/check             dry-run a string against rules

The router also exposes the `inspect_payload` helper for the model-calling
code paths (qa_router / work_router) to import directly without going
through HTTP.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.services import model_gateway_service as gateway
from app.services.auth_service import AuthService
from app.models.model_gateway import GatewayKeyword

router = APIRouter(prefix="/api/v1/gateway", tags=["model-gateway"])


# --- helpers ---------------------------------------------------------------

def _require_admin(db: Session, user) -> None:
    if not AuthService.check_permission(db, str(user.id), "model", "manage"):
        raise HTTPException(status_code=403, detail="Admin permission required")


def _keyword_to_dict(kw: GatewayKeyword) -> Dict[str, Any]:
    return {
        "id": str(kw.id),
        "name": kw.name,
        "description": kw.description or "",
        "patterns": list(kw.patterns or []),
        "intercept": bool(kw.intercept),
        "semantic": bool(kw.semantic),
        "context_window": int(kw.context_window or 0),
        "enabled": bool(kw.enabled),
        "action": kw.action or "block",
        "created_at": kw.created_at.isoformat() if kw.created_at else None,
        "updated_at": kw.updated_at.isoformat() if kw.updated_at else None,
    }


# --- schemas ---------------------------------------------------------------

VALID_ACTIONS = {"block", "warn", "redact", "audit"}


class KeywordCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    patterns: List[str] = Field(min_length=1, max_length=64)
    intercept: bool = True
    semantic: bool = False
    context_window: int = Field(default=24, ge=0, le=512)
    enabled: bool = True
    action: str = "block"

    @field_validator("patterns")
    @classmethod
    def _v_patterns(cls, v: List[str]) -> List[str]:
        out = []
        for p in v:
            if not isinstance(p, str):
                raise ValueError("patterns must be strings")
            p = p.strip()
            if not p:
                continue
            if len(p) > 256:
                raise ValueError(f"pattern too long: {p[:40]}...")
            out.append(p)
        if not out:
            raise ValueError("at least one non-empty pattern required")
        return out

    @field_validator("action")
    @classmethod
    def _v_action(cls, v: str) -> str:
        v = (v or "").lower().strip()
        if v not in VALID_ACTIONS:
            raise ValueError(f"action must be one of {sorted(VALID_ACTIONS)}")
        return v


class KeywordUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=500)
    patterns: Optional[List[str]] = Field(default=None, min_length=1, max_length=64)
    intercept: Optional[bool] = None
    semantic: Optional[bool] = None
    context_window: Optional[int] = Field(default=None, ge=0, le=512)
    enabled: Optional[bool] = None
    action: Optional[str] = None


class CheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    source: str = Field(default="settings.test", max_length=32)
    extra_context: str = Field(default="", max_length=4000)


# --- routes ----------------------------------------------------------------

@router.get("/keywords")
async def list_keywords(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _require_admin(db, current_user)
    rows = db.query(GatewayKeyword).order_by(GatewayKeyword.created_at.desc()).all()
    return [_keyword_to_dict(r) for r in rows]


@router.post("/keywords", status_code=201)
async def create_keyword(
    body: KeywordCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(db, current_user)
    kw = GatewayKeyword(
        id=str(uuid.uuid4()),
        name=body.name.strip(),
        description=body.description,
        patterns=body.patterns,
        intercept=1 if body.intercept else 0,
        semantic=1 if body.semantic else 0,
        context_window=int(body.context_window),
        enabled=1 if body.enabled else 0,
        action=body.action,
    )
    db.add(kw)
    db.commit()
    db.refresh(kw)
    gateway.invalidate_cache()
    return _keyword_to_dict(kw)


@router.patch("/keywords/{keyword_id}")
async def update_keyword(
    keyword_id: str,
    body: KeywordUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(db, current_user)
    kw = db.query(GatewayKeyword).filter(GatewayKeyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found")
    data = body.model_dump(exclude_unset=True)
    if "action" in data and data["action"] is not None:
        if data["action"] not in VALID_ACTIONS:
            raise HTTPException(status_code=422, detail=f"action must be one of {sorted(VALID_ACTIONS)}")
        kw.action = data["action"]
    if "name" in data and data["name"] is not None:
        kw.name = data["name"].strip()
    if "description" in data and data["description"] is not None:
        kw.description = data["description"]
    if "patterns" in data and data["patterns"] is not None:
        cleaned = [str(p).strip() for p in data["patterns"] if str(p).strip()]
        if not cleaned:
            raise HTTPException(status_code=422, detail="patterns cannot be empty")
        kw.patterns = cleaned
    if "intercept" in data and data["intercept"] is not None:
        kw.intercept = 1 if data["intercept"] else 0
    if "semantic" in data and data["semantic"] is not None:
        kw.semantic = 1 if data["semantic"] else 0
    if "context_window" in data and data["context_window"] is not None:
        kw.context_window = int(data["context_window"])
    if "enabled" in data and data["enabled"] is not None:
        kw.enabled = 1 if data["enabled"] else 0
    db.commit()
    db.refresh(kw)
    gateway.invalidate_cache()
    return _keyword_to_dict(kw)


@router.delete("/keywords/{keyword_id}")
async def delete_keyword(
    keyword_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(db, current_user)
    kw = db.query(GatewayKeyword).filter(GatewayKeyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found")
    db.delete(kw)
    db.commit()
    gateway.invalidate_cache()
    return {"id": keyword_id, "message": "deleted"}


@router.post("/keywords/{keyword_id}/toggle")
async def toggle_keyword(
    keyword_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(db, current_user)
    kw = db.query(GatewayKeyword).filter(GatewayKeyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found")
    kw.enabled = 0 if kw.enabled else 1
    db.commit()
    db.refresh(kw)
    gateway.invalidate_cache()
    return _keyword_to_dict(kw)


@router.get("/stats")
async def get_stats(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _require_admin(db, current_user)
    return gateway.stats(db)


@router.get("/detections")
async def get_detections(
    limit: int = 100,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(db, current_user)
    return gateway.recent_detections(db, limit=max(1, min(int(limit), 500)))


@router.post("/check")
async def dry_run_check(
    body: CheckRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Dry-run: feed text through the gateway rules WITHOUT recording a
    detection (source=settings.test). Useful for the admin UI to show
    'if you saved this rule, it would match X% of recent prompts'."""
    _require_admin(db, current_user)
    result = gateway.inspect(
        db,
        body.text,
        source=body.source or "settings.test",
        user_id=str(current_user.id),
        extra_context=body.extra_context,
    )
    return result.to_dict()
