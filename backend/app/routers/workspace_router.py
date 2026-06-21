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
from app.services.workspace_service import require_workspace_access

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
    # I3: authz gate. Default is "open" (any authenticated user).
    # Set WORKSPACE_AUTHZ=admin in production to require is_admin=True.
    require_workspace_access(current_user)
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

# Maximum text size we inline for the Code tab. Larger files return a
# `truncated` flag and a slice of the head so the preview stays responsive.
_PREVIEW_MAX_BYTES = 256 * 1024  # 256 KiB
# Extensions we render as text. Anything else falls through to a base64
# payload that the front-end can offer to download.
_TEXT_EXT = {
    ".txt", ".md", ".markdown", ".rst",
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".css", ".scss", ".less", ".html", ".htm", ".xml", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".sql", ".go", ".rs", ".java", ".kt", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp", ".rb", ".php", ".pl", ".lua", ".r", ".dart", ".vue", ".svelte", ".env", ".gitignore", ".gitattributes", ".editorconfig", ".dockerignore", ".log", ".csv", ".tsv",
}


def _classify(path: str) -> str:
    lower = path.lower()
    for ext in _TEXT_EXT:
        if lower.endswith(ext):
            return "text"
    return "binary"


@router.get("/file")
async def read_workspace_file(
    path: str = Query(..., description="Relative path within workspace root"),
    current_user=Depends(get_current_user),
):
    """Read a single file from the workspace for the Code tab preview.

    Security: the path is resolved against WORKSPACE_ROOT and any traversal
    outside the root (e.g. `..\\..\\windows\\system32`) is rejected with 403
    before touching the filesystem. Symlinks are followed by `os.path.realpath`
    so a symlink that escapes the root is also rejected.
    """
    base = os.path.abspath(WORKSPACE_ROOT)
    target = os.path.normpath(os.path.join(base, path))
    real_target = os.path.realpath(target)
    if not (real_target == base or real_target.startswith(base + os.sep)):
        raise HTTPException(status_code=403, detail="Access denied: path outside workspace")

    if not os.path.exists(real_target):
        raise HTTPException(status_code=404, detail="File not found")
    if not os.path.isfile(real_target):
        raise HTTPException(status_code=400, detail="Not a regular file")

    stat = os.stat(real_target)
    size = stat.st_size
    truncated = size > _PREVIEW_MAX_BYTES
    rel_path = os.path.relpath(real_target, base).replace("\\", "/")
    kind = _classify(rel_path)
    if kind != "text":
        import base64
        with open(real_target, "rb") as f:
            data = f.read(_PREVIEW_MAX_BYTES if truncated else size)
        return {
            "path": rel_path,
            "name": os.path.basename(real_target),
            "size": size,
            "truncated": truncated,
            "kind": "binary",
            "mime": "application/octet-stream",
            "encoding": "base64",
            "content": base64.b64encode(data).decode("ascii"),
        }
    with open(real_target, "rb") as f:
        data = f.read(_PREVIEW_MAX_BYTES if truncated else size)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
    return {
        "path": rel_path,
        "name": os.path.basename(real_target),
        "size": size,
        "truncated": truncated,
        "kind": "text",
        "encoding": "utf-8",
        "content": text,
    }

@router.get("/capabilities")
async def workspace_capabilities(current_user=Depends(get_current_user)) -> dict:
    """Return the operator's effective sandbox capabilities.

    M2: the front-end reads this to decide which permission toggles
    (read / edit / run / web) to enable. We derive capabilities from
    the user record + workspace service. For the dev environment the
    defaults are open; production deploys can gate via auth.
    """
    import os as _os
    return {
        "user": {
            "id": str(current_user.id),
            "is_admin": bool(getattr(current_user, "is_admin", False)),
        },
        "capabilities": {
            "read":  True,
            "edit":  _os.getenv("ZCODE_ALLOW_EDIT", "1") == "1",
            "run":   _os.getenv("ZCODE_ALLOW_RUN",  "1") == "1",
            "web":   _os.getenv("ZCODE_ALLOW_WEB",  "1") == "1",
        },
        "worktree_available": _os.path.exists(_os.getenv("WORKSPACE_ROOT", "./workspace")),
    }

@router.get("/proxy")
async def workspace_proxy(url: str, current_user=Depends(get_current_user)) -> dict:
    """M1: server-side fetch + simple HTML title/text extraction.

    Returns { url, status, title, content_type, text (truncated) }. The
    front-end BrowserView shows the title and a text preview. We do
    NOT inject the full HTML into the SPA (XSS risk); we only ship
    plain text. For real browser automation, see the Computer-Use
    milestones in FAKE_FEATURES.md.
    """
    import httpx as _httpx
    import re as _re
    if not url.lower().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="url must start with http(s)://")
    try:
        async with _httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Z-code-Proxy/1.0"})
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"upstream error: {e}")
    raw = r.text or ""
    title_m = _re.search(r"<title[^>]*>(.*?)</title>", raw, _re.IGNORECASE | _re.DOTALL)
    title = (title_m.group(1).strip() if title_m else "")[:200]
    text = _re.sub(r"<script.*?</script>", " ", raw, flags=_re.IGNORECASE | _re.DOTALL)
    text = _re.sub(r"<style.*?</style>", " ", text, flags=_re.IGNORECASE | _re.DOTALL)
    text = _re.sub(r"<[^>]+>", " ", text)
    text = _re.sub(r"\s+", " ", text).strip()
    return {
        "url": url,
        "status": r.status_code,
        "content_type": r.headers.get("content-type", ""),
        "title": title,
        "text": text[:2000],
    }

@router.post("/capabilities/probe")
async def capabilities_probe(body: dict, current_user=Depends(get_current_user)) -> dict:
    """H3: actually run a sandboxed preflight for the requested capabilities.

    For each capability in `body.capabilities` we run a small
    allowlisted python command. Output + exit code tell us whether
    the capability is available on this server.

    Real implementations (browser automation, sandbox MCP) will
    replace the placeholder probe commands. For now the probes
    confirm:
      read  -> os.listdir(WORKSPACE_ROOT) succeeds
      edit  -> tempfile.NamedTemporaryFile + write works
      run   -> python -c "import sys; print(sys.version)" succeeds
      web   -> we hit a known endpoint via httpx
    """
    import os as _os
    import time
    import tempfile
    import httpx as _httpx
    wanted = list(body.get("capabilities") or [])
    out = {}
    base = _os.getenv("WORKSPACE_ROOT", "./workspace")
    for cap in wanted:
        t0 = time.time()
        if cap == "read":
            try:
                _os.makedirs(base, exist_ok=True)
                items = _os.listdir(base)
                out["read"] = {"ok": True, "items": len(items), "ms": int((time.time()-t0)*1000)}
            except Exception as e:
                out["read"] = {"ok": False, "error": str(e)}
        elif cap == "edit":
            try:
                with tempfile.NamedTemporaryFile("w+", delete=False, dir=base, suffix=".probe") as f:
                    f.write("ok")
                    tmp = f.name
                _os.unlink(tmp)
                out["edit"] = {"ok": True, "ms": int((time.time()-t0)*1000)}
            except Exception as e:
                out["edit"] = {"ok": False, "error": str(e)}
        elif cap == "run":
            try:
                import subprocess as _sp
                p = _sp.run(["python", "-c", "import sys; print(sys.version.split()[0])"], capture_output=True, text=True, timeout=5)
                out["run"] = {"ok": p.returncode == 0, "version": p.stdout.strip(), "ms": int((time.time()-t0)*1000)}
            except Exception as e:
                out["run"] = {"ok": False, "error": str(e)}
        elif cap == "web":
            try:
                with _httpx.Client(timeout=5) as c:
                    r = c.get("https://example.com/")
                out["web"] = {"ok": r.status_code == 200, "status": r.status_code, "ms": int((time.time()-t0)*1000)}
            except Exception as e:
                out["web"] = {"ok": False, "error": str(e)}
        else:
            out[cap] = {"ok": False, "error": "unknown capability"}
    return {"probed": wanted, "results": out}
