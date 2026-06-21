# -*- coding: utf-8 -*-
"""Workspace service to align goals, plans, and computer-use behavior."""
from __future__ import annotations

import uuid
from typing import Dict, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.workspace import WorkspaceGoal, WorkspacePlan, WorkspaceSession
from app.models.user import User


class WorkspaceService:
    @staticmethod
    def get_snapshot(db: Session, user: User) -> Dict:
        goal = (
            db.query(WorkspaceGoal)
            .filter(WorkspaceGoal.owner_id == str(user.id))
            .order_by(desc(WorkspaceGoal.updated_at))
            .first()
        )
        plan = (
            db.query(WorkspacePlan)
            .filter(WorkspacePlan.owner_id == str(user.id))
            .order_by(desc(WorkspacePlan.updated_at))
            .first()
        )
        session = (
            db.query(WorkspaceSession)
            .filter(WorkspaceSession.owner_id == str(user.id))
            .order_by(desc(WorkspaceSession.updated_at))
            .first()
        )

        token_used = int(user.token_used or 0)
        token_limit = int(user.token_limit or 0)
        if token_limit > 0:
            context_total = max(token_limit, 1)
        else:
            context_total = 1000
            token_used = min(token_used, context_total)

        return {
            "user": {
                "id": str(user.id),
                "username": user.username,
                "display_name": user.display_name,
                "identity_id": str(user.identity_id) if user.identity_id else None,
            },
            "context": {
                "used": token_used,
                "total": context_total,
            },
            "goal": {
                "status": goal.status if goal else "inactive",
                "title": goal.title if goal else None,
                "summary": goal.summary if goal else None,
            },
            "plan": {
                "currentStep": plan.current_step if plan else None,
                "steps": plan.steps if plan else [],
            },
            "computerUse": {
                "status": session.computer_use_status if session else "idle",
                "activeTools": session.active_tools if session else [],
            },
        }

    @staticmethod
    def ensure_default_workspace(db: Session, user: User) -> Dict:
        changed = False
        if not db.query(WorkspaceGoal).filter(WorkspaceGoal.owner_id == str(user.id)).first():
            db.add(
                WorkspaceGoal(
                    id=str(uuid.uuid4()),
                    owner_id=str(user.id),
                    title="Align enterprise workspace with Codex",
                    status="active",
                    summary="Keep the operator shell simple while capturing goals, plans, and computer-use status.",
                )
            )
            changed = True
        if not db.query(WorkspacePlan).filter(WorkspacePlan.owner_id == str(user.id)).first():
            db.add(
                WorkspacePlan(
                    id=str(uuid.uuid4()),
                    owner_id=str(user.id),
                    current_step="Wire workspace snapshots into the enterprise UI",
                    steps=[
                        "Capture high-level goal",
                        "Expose current plan step",
                        "Mirror computer-use status",
                    ],
                )
            )
            changed = True
        if not db.query(WorkspaceSession).filter(WorkspaceSession.owner_id == str(user.id)).first():
            db.add(
                WorkspaceSession(
                    id=str(uuid.uuid4()),
                    owner_id=str(user.id),
                    computer_use_status="idle",
                    active_tools=[],
                )
            )
            changed = True
        if changed:
            db.commit()
        return WorkspaceService.get_snapshot(db, user)
    @staticmethod
    def update_goal(db: Session, user: User, title: str | None = None, status: str | None = None, summary: str | None = None) -> Dict:
        goal = db.query(WorkspaceGoal).filter(WorkspaceGoal.owner_id == str(user.id)).first()
        if not goal:
            goal = WorkspaceGoal(id=str(uuid.uuid4()), owner_id=str(user.id), title=title or 'Untitled goal', status=status or 'active', summary=summary)
            db.add(goal)
        else:
            if title is not None:
                goal.title = title
            if status is not None:
                goal.status = status
            if summary is not None:
                goal.summary = summary
        db.commit()
        return WorkspaceService.get_snapshot(db, user)

    @staticmethod
    def update_plan(db: Session, user: User, current_step: str | None = None, steps: list[str] | None = None) -> Dict:
        plan = db.query(WorkspacePlan).filter(WorkspacePlan.owner_id == str(user.id)).first()
        if not plan:
            plan = WorkspacePlan(id=str(uuid.uuid4()), owner_id=str(user.id), current_step=current_step or '', steps=steps or [])
            db.add(plan)
        else:
            if current_step is not None:
                plan.current_step = current_step
            if steps is not None:
                plan.steps = steps
        db.commit()
        return WorkspaceService.get_snapshot(db, user)

    @staticmethod
    def update_computer_use(db: Session, user: User, status: str | None = None, active_tools: list[str] | None = None) -> Dict:
        session = db.query(WorkspaceSession).filter(WorkspaceSession.owner_id == str(user.id)).first()
        if not session:
            session = WorkspaceSession(id=str(uuid.uuid4()), owner_id=str(user.id), computer_use_status=status or 'idle', active_tools=active_tools or [])
            db.add(session)
        else:
            if status is not None:
                session.computer_use_status = status
            if active_tools is not None:
                session.active_tools = active_tools
        db.commit()
        return WorkspaceService.get_snapshot(db, user)

# I3: authz gate. WORKSPACE_AUTHZ=admin requires is_admin=True;
# default "open" lets any authenticated user list/read.
def require_workspace_access(current_user) -> None:
    import os as _os
    authz = (_os.getenv("WORKSPACE_AUTHZ", "open") or "open").lower()
    if authz == "admin":
        from fastapi import HTTPException
        if current_user is None or not getattr(current_user, "is_admin", False):
            raise HTTPException(status_code=403, detail="Workspace is admin-only")
