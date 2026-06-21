# v8-B12: work conversation history persistence + endpoints.
from __future__ import annotations
import uuid as _uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.models.work_history import WorkHistoryItem


def record_work_history(db: Session, owner_id: str, *, role: str, question: str, answer: str,
                        plan_steps: list, tools: list, model: str, goal_title: str) -> None:
    """Persist one (user question / assistant answer) pair. Best-effort."""
    try:
        db.add(WorkHistoryItem(
            id=str(_uuid.uuid4()),
            owner_id=owner_id,
            role=role,
            question=(question or "")[:8000],
            answer=(answer or "")[:16000],
            plan_steps=plan_steps or [],
            tools=tools or [],
            model=(model or "default")[:64],
            goal_title=(goal_title or "")[:256],
        ))
        db.commit()
    except Exception:
        db.rollback()


# Mounted under the same /api/v1/work prefix in work_router.
work_history_router = APIRouter(prefix="/api/v1/work", tags=["work-history"])


@work_history_router.get("/history")
async def get_work_history(limit: int = 50,
                           current_user=Depends(get_current_user),
                           db: Session = Depends(get_db)):
    """v8-B12: recent work messages for this user, oldest first.

    WorkPage calls this on mount to restore the visible thread. limit is
    capped at 200 so a fresh load doesn't pull megabytes of history.
    """
    safe_limit = max(1, min(int(limit or 50), 200))
    rows = (db.query(WorkHistoryItem)
              .filter(WorkHistoryItem.owner_id == str(current_user.id))
              .order_by(WorkHistoryItem.created_at.asc())
              .limit(safe_limit).all())
    return [{
        "id": str(r.id),
        "role": r.role,
        "question": r.question,
        "answer": r.answer,
        "plan_steps": r.plan_steps or [],
        "tools": r.tools or [],
        "model": r.model,
        "goal_title": r.goal_title,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    } for r in rows]


@work_history_router.delete("/history")
async def clear_work_history(current_user=Depends(get_current_user),
                             db: Session = Depends(get_db)):
    """v8-B12: wipe this user's history (used by the New conversation button)."""
    db.query(WorkHistoryItem).filter(WorkHistoryItem.owner_id == str(current_user.id)).delete()
    db.commit()
    return {"message": "cleared"}


@work_history_router.get('/sessions')
async def list_work_sessions(current_user=Depends(get_current_user),
                             db: Session = Depends(get_db)):
    """v13: group history items by goal_title into sessions for the left
    sidebar. Each session has an id (the goal_title slug), a label,
    the number of turns, and the last-activity timestamp.
    """
    from collections import OrderedDict
    rows = (db.query(WorkHistoryItem)
              .filter(WorkHistoryItem.owner_id == str(current_user.id))
              .order_by(WorkHistoryItem.created_at.asc())
              .limit(500).all())
    sessions = OrderedDict()
    for r in rows:
        key = (r.goal_title or '').strip() or '(no goal)'
        if key not in sessions:
            sessions[key] = {
                'id': key,
                'label': key,
                'turns': 0,
                'first_at': r.created_at.isoformat() if r.created_at else None,
                'last_at': r.created_at.isoformat() if r.created_at else None,
                'model': r.model or 'default',
            }
        s = sessions[key]
        s['turns'] += 1
        s['last_at'] = r.created_at.isoformat() if r.created_at else s['last_at']
    return list(sessions.values())