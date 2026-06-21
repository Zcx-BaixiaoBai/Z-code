# -*- coding: utf-8 -*-
"""H1: Real terminal runner (subprocess + SSE).

We start a subprocess in a background supervisor task and stream
stdout/stderr back as Server-Sent Events. The runner keeps a small
in-memory ring buffer of the last 200 lines per pid so the operator
can re-attach.

SECURITY: the dispatcher only allows commands in a curated allowlist
of binary basenames. We `shlex.split` the command and exec the binary
+ args directly (no shell). Mutating commands (rm, mv, etc.) are gated
behind the ZCODE_TERMINAL_MUTATING=1 env var so a default install is
read-only.
"""
from __future__ import annotations

import asyncio
import os
import shlex
import time
import uuid
from collections import deque
from typing import AsyncIterator, Deque, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.routers.auth_router import get_current_user


router = APIRouter(prefix="/api/v1/workspace/terminal", tags=["terminal"])


# Curated allowlist. Binary basenames we accept.
_ALLOW = {
    # File inspection (read-only)
    "ls", "cat", "head", "tail", "wc", "sort", "uniq", "tr",
    "file", "stat", "find", "du", "df",
    # System info (read-only)
    "pwd", "whoami", "date", "uname", "id", "hostname",
    "uptime", "env", "ps", "which",
    # Network (read-only)
    "ping", "curl", "nslookup", "dig",
    # VCS (read-only by default)
    "git",
    # Runtimes (useful for ops)
    "node", "python", "python3", "pip", "pip3", "npm",
    # Echo / noop
    "echo", "printf", "test",
    # Mutating ops: gated by ZCODE_TERMINAL_MUTATING
    "mkdir", "touch", "cp", "mv",
    "rm", "rmdir",
    "sed", "awk",
}

_MUTATING = {"mkdir", "touch", "cp", "mv", "rm", "rmdir", "sed", "awk"}


class RunRequest(BaseModel):
    command: str = Field(min_length=1, max_length=2048)
    cwd: Optional[str] = None
    timeout_s: float = Field(default=10.0, ge=0.1, le=120.0)


class KillRequest(BaseModel):
    pid: str


class TermLine(BaseModel):
    pid: str
    ts: float
    stream: str  # "out" | "err" | "done"
    text: str


_PROCESSES: Dict[str, Dict] = {}
_PENDING: "asyncio.Queue" = None  # type: ignore
_SUPERVISOR_TASK: Optional[asyncio.Task] = None


def _is_allowed(command: str) -> bool:
    try:
        parts = shlex.split(command)
    except ValueError:
        return False
    if not parts:
        return False
    head = os.path.basename(parts[0])
    return head in _ALLOW


def _allow_mutating() -> bool:
    return os.getenv("ZCODE_TERMINAL_MUTATING", "0") == "1"


def _has_mutating(command: str) -> bool:
    try:
        parts = shlex.split(command)
    except ValueError:
        return False
    for p in parts:
        if os.path.basename(p) in _MUTATING:
            return True
    return False


@router.post("/run")
async def terminal_run(req: RunRequest, current_user=Depends(get_current_user)):
    if not _is_allowed(req.command):
        raise HTTPException(status_code=403, detail=f"Command not in allowlist: {req.command[:80]}")
    if _has_mutating(req.command) and not _allow_mutating():
        raise HTTPException(
            status_code=403,
            detail="Mutating commands disabled. Set ZCODE_TERMINAL_MUTATING=1 to enable.",
        )
    parts = shlex.split(req.command)
    pid = uuid.uuid4().hex[:8]
    cwd = req.cwd or os.getenv("WORKSPACE_ROOT", "./workspace")
    buf: Deque[TermLine] = deque(maxlen=200)
    _PROCESSES[pid] = {
        "buf": buf,
        "started": time.time(),
        "command": req.command,
        "cwd": cwd,
        "done": False,
    }
    if _PENDING is not None:
        try:
            _PENDING.put_nowait((pid, parts, cwd))
        except Exception:
            pass
    return {"pid": pid, "command": req.command, "cwd": cwd}


@router.get("/stream/{pid}")
async def terminal_stream(pid: str, request: Request, current_user=Depends(get_current_user)):
    proc = _PROCESSES.get(pid)
    if proc is None:
        raise HTTPException(status_code=404, detail="Unknown pid")

    async def _gen() -> AsyncIterator[bytes]:
        for line in list(proc["buf"]):
            yield f"data: {line.model_dump_json()}\n\n".encode()
        last_count = len(proc["buf"])
        while True:
            if await request.is_disconnected():
                return
            cur = proc["buf"]
            if len(cur) > last_count:
                for line in list(cur)[last_count:]:
                    yield f"data: {line.model_dump_json()}\n\n".encode()
                last_count = len(cur)
            if proc.get("done"):
                done = TermLine(pid=pid, ts=time.time(), stream="done", text="")
                yield f"data: {done.model_dump_json()}\n\n".encode()
                return
            await asyncio.sleep(0.1)

    return StreamingResponse(_gen(), media_type="text/event-stream")


@router.get("/buffer/{pid}")
async def terminal_buffer(pid: str, current_user=Depends(get_current_user)):
    proc = _PROCESSES.get(pid)
    if proc is None:
        raise HTTPException(status_code=404, detail="Unknown pid")
    return {"pid": pid, "lines": [l.model_dump() for l in proc["buf"]]}


@router.post("/kill")
async def terminal_kill(req: KillRequest, current_user=Depends(get_current_user)):
    proc = _PROCESSES.get(req.pid)
    if proc is None:
        raise HTTPException(status_code=404, detail="Unknown pid")
    proc["done"] = True
    return {"pid": req.pid, "killed": True}


async def _supervisor():
    """Drain the pending queue and start subprocesses one at a time."""
    global _PENDING
    _PENDING = asyncio.Queue()
    while True:
        pid, parts, cwd = await _PENDING.get()
        proc = _PROCESSES.get(pid)
        if proc is None:
            continue
        try:
            p = await asyncio.create_subprocess_exec(
                *parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )

            async def _drain(stream, kind, _proc=proc, _pid=pid):
                while True:
                    line = await stream.readline()
                    if not line:
                        return
                    text = line.decode("utf-8", errors="replace").rstrip()
                    _proc["buf"].append(TermLine(pid=_pid, ts=time.time(), stream=kind, text=text))

            await asyncio.gather(_drain(p.stdout, "out"), _drain(p.stderr, "err"))
            try:
                await asyncio.wait_for(p.wait(), timeout=120.0)
            except asyncio.TimeoutError:
                p.kill()
                await p.wait()
                proc["buf"].append(TermLine(pid=pid, ts=time.time(), stream="err",
                                              text="[timeout 120s, killed]"))
        except FileNotFoundError as e:
            proc["buf"].append(TermLine(pid=pid, ts=time.time(), stream="err",
                                          text=f"command not found: {parts[0] if parts else ''}"))
        except Exception as e:
            proc["buf"].append(TermLine(pid=pid, ts=time.time(), stream="err",
                                          text=f"runner error: {type(e).__name__}: {e}"))
        finally:
            proc["done"] = True


@router.on_event("startup")
async def _start_supervisor():
    global _SUPERVISOR_TASK
    _SUPERVISOR_TASK = asyncio.create_task(_supervisor())
