# -*- coding: utf-8 -*-
"""Workspace API surface for goal, plan, computer-use, and file browsing."""
import os
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/api/v1/workspace", tags=["workspace"])


@router.get("/status")
async def get_workspace_status(current_user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Return a compact workspace status snapshot for the frontend shell."""
    return WorkspaceService.ensure_default_workspace(db, current_user)


class UpdateGoalRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    summary: Optional[str] = None


class UpdatePlanRequest(BaseModel):
    current_step: Optional[str] = None
    steps: Optional[List[str]] = None


class UpdateComputerUseRequest(BaseModel):
    status: Optional[str] = None
    active_tools: Optional[List[str]] = None


@router.put("/goal")
async def update_goal(payload: UpdateGoalRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return WorkspaceService.update_goal(db, current_user, payload.title, payload.status, payload.summary)


@router.put("/plan")
async def update_plan(payload: UpdatePlanRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return WorkspaceService.update_plan(db, current_user, payload.current_step, payload.steps)


@router.put("/computer-use")
async def update_computer_use(payload: UpdateComputerUseRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return WorkspaceService.update_computer_use(db, current_user, payload.status, payload.active_tools)


def _project_root() -> str:
    """Project root is the parent of the `backend/` directory. Resolved from
    this file's location, not cwd, so it works the same in dev and deploy."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", ".."))


def _default_workspace_root() -> str:
    """Default workspace root is <project>/workspace/."""
    return os.path.join(_project_root(), "workspace")


def _resolve_workspace_root() -> str:
    """Resolve WORKSPACE_ROOT in a stable, deployment-agnostic way.

    Order of precedence:
    1. If WORKSPACE_ROOT is set to an absolute path, use it as-is.
    2. If WORKSPACE_ROOT is set to a relative path, resolve it against the
       project root (not the backend cwd) so `./workspace` always means
       `<project>/workspace`, regardless of where uvicorn is launched from.
    3. If WORKSPACE_ROOT is not set, fall back to the project-root default.
    """
    raw = os.getenv("WORKSPACE_ROOT")
    if not raw:
        return _default_workspace_root()
    if os.path.isabs(raw):
        return os.path.normpath(raw)
    return os.path.normpath(os.path.join(_project_root(), raw))


WORKSPACE_ROOT = _resolve_workspace_root()


@router.get("/files")
async def list_workspace_files(
    path: str = Query(".", description="Relative path within workspace root"),
    current_user=Depends(get_current_user),
):
    """List files and directories in the workspace file system."""
    base = os.path.abspath(WORKSPACE_ROOT)
    target = os.path.normpath(os.path.join(base, path))

    if not target.startswith(base):
        raise HTTPException(status_code=403, detail="Access denied: path outside workspace")

    if not os.path.exists(target):
        os.makedirs(target, exist_ok=True)

    if not os.path.isdir(target):
        stat = os.stat(target)
        return {
            "path": path,
            "files": [{
                "name": os.path.basename(target),
                "path": path,
                "is_dir": False,
                "size": stat.st_size,
            }],
        }

    entries = []
    try:
        for name in sorted(os.listdir(target)):
            full_path = os.path.join(target, name)
            rel_path = os.path.relpath(full_path, base).replace("\\", "/")
            is_dir = os.path.isdir(full_path)
            size = os.path.getsize(full_path) if not is_dir else None
            entries.append({
                "name": name,
                "path": rel_path,
                "is_dir": is_dir,
                "size": size,
            })
    except PermissionError:
        raise HTTPException(status_code=403, detail="Permission denied")

    return {"path": path, "files": entries}
