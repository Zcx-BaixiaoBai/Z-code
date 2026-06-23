# -*- coding: utf-8 -*-
"""Analytics router: conversation stats + pattern detection + skill distillation."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from app.routers.auth_router import get_current_user
from app.services.auth_service import AuthService
from app.services.analytics_service import (
    cluster_recent_questions, get_cluster_conversations, overview,
)
from app.services.skill_distill_service import (
    distill_skill_from_cluster, save_distilled_skill,
)
from app.database.connection import get_db
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


def _require_admin(db, user):
    if not AuthService.check_permission(db, str(user.id), "kb", "manage"):
        raise HTTPException(status_code=403, detail="admin permission required")


class OverviewResponse(BaseModel):
    lookback_days: int
    work_dispatches: int
    work_active_users: int
    qa_questions: int
    qa_active_users: int


class ClusterResponse(BaseModel):
    id: str
    label: str
    size: int
    unique_users: int
    last_activity: Optional[str] = None
    score: float
    sample_questions: List[str]
    sample_answers: List[str]


class DistillRequest(BaseModel):
    label: str
    save: bool = False


class DistillResponse(BaseModel):
    skill: Optional[dict] = None
    saved: bool = False
    skipped: Optional[bool] = None
    reason: Optional[str] = None
    error: Optional[str] = None


@router.get("/overview", response_model=OverviewResponse)
async def get_overview(lookback_days: int = 30,
                       db: Session = Depends(get_db),
                       current_user=Depends(get_current_user)):
    _require_admin(db, current_user)
    return OverviewResponse(**overview(db, lookback_days=lookback_days))


@router.get("/patterns", response_model=List[ClusterResponse])
async def get_patterns(lookback_days: int = 30,
                       min_cluster_size: int = 3,
                       db: Session = Depends(get_db),
                       current_user=Depends(get_current_user)):
    _require_admin(db, current_user)
    clusters = cluster_recent_questions(
        db, lookback_days=lookback_days, min_cluster_size=min_cluster_size,
    )
    return [ClusterResponse(**c) for c in clusters]


@router.get("/cluster/{label:path}/conversations")
async def get_cluster(label: str, lookback_days: int = 30,
                      db: Session = Depends(get_db),
                      current_user=Depends(get_current_user)):
    _require_admin(db, current_user)
    rows = get_cluster_conversations(db, label=label, lookback_days=lookback_days)
    return {"label": label, "count": len(rows), "conversations": rows}


@router.post("/distill", response_model=DistillResponse)
async def distill(req: DistillRequest,
                  db: Session = Depends(get_db),
                  current_user=Depends(get_current_user)):
    _require_admin(db, current_user)
    convs = get_cluster_conversations(db, label=req.label)
    if not convs:
        raise HTTPException(status_code=404, detail="no conversations in cluster")
    skill = await distill_skill_from_cluster(db, req.label, convs)
    if skill.get("error"):
        return DistillResponse(error=skill["error"])
    if req.save:
        try:
            res = save_distilled_skill(db, skill)
            return DistillResponse(
                skill=res.get("saved") or skill,
                saved=not res.get("skipped", False),
                skipped=res.get("skipped", False),
                reason=res.get("reason"),
            )
        except Exception as e:
            return DistillResponse(skill=skill, error="save failed: " + str(e))
    return DistillResponse(skill=skill)
