# -*- coding: utf-8 -*-
"""I2: per-user work session persistence.

A WorkSession is a labelled thread anchored on the sidebar. The
operator opens one from the sidebar with a unique id; WorkPage reads
/api/v1/work/sessions/{id} on mount to restore the goal title and
POSTs back updates as the operator edits it. Sessions also have a
goal_title the next dispatch carries as the goal label.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.work_session import WorkSession
from app.routers.auth_router import get_current_user


router = APIRouter(prefix="/api/v1/work/sessions", tags=["work-sessions"])


class SessionCreate(BaseModel):
    title: str = Field(default="", max_length=256)
    initial_goal: str = Field(default="", max_length=2048)
    session_id: Optional[str] = Field(default=None, max_length=64)


class SessionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=256)
    initial_goal: Optional[str] = Field(default=None, max_length=2048)


class SessionOut(BaseModel):
    id: str
    owner_id: str
    title: str
    initial_goal: str
    created_at: str
    updated_at: str

    @classmethod
    def from_orm_obj(cls, s: WorkSession) -> "SessionOut":
        return cls(
            id=s.id, owner_id=s.owner_id,
            title=s.title or "", initial_goal=s.initial_goal or "",
            created_at=s.created_at.isoformat() if s.created_at else "",
            updated_at=s.updated_at.isoformat() if s.updated_at else "",
        )


@router.post("", response_model=SessionOut)
async def create_session(body: SessionCreate, current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> SessionOut:
    sid = body.session_id or str(uuid.uuid4())
    s = WorkSession(
        id=sid,
        owner_id=str(current_user.id),
        title=body.title,
        initial_goal=body.initial_goal,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return SessionOut.from_orm_obj(s)


@router.get("", response_model=List[SessionOut])
async def list_sessions(current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> List[SessionOut]:
    rows = db.query(WorkSession).filter(WorkSession.owner_id == str(current_user.id)).order_by(WorkSession.updated_at.desc()).all()
    return [SessionOut.from_orm_obj(s) for s in rows]


@router.get("/{session_id}", response_model=SessionOut)
async def get_session(session_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> SessionOut:
    s = db.query(WorkSession).filter(WorkSession.id == session_id, WorkSession.owner_id == str(current_user.id)).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionOut.from_orm_obj(s)


@router.patch("/{session_id}", response_model=SessionOut)
async def update_session(session_id: str, body: SessionUpdate, current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> SessionOut:
    s = db.query(WorkSession).filter(WorkSession.id == session_id, WorkSession.owner_id == str(current_user.id)).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found")
    if body.title is not None:
        s.title = body.title
    if body.initial_goal is not None:
        s.initial_goal = body.initial_goal
    s.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(s)
    return SessionOut.from_orm_obj(s)


@router.delete("/{session_id}")
async def delete_session(session_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    s = db.query(WorkSession).filter(WorkSession.id == session_id, WorkSession.owner_id == str(current_user.id)).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(s)
    db.commit()
    return {"deleted": session_id}
