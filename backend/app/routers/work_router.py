# -*- coding: utf-8 -*-
"""Work (Agent dispatch) API surface.

Wires the Work page composer into the real backend so that toggles (Goal,
Plan, Computer-Use, permissions, model) actually shape the answer instead of
hitting a hard-coded `composeAnswer` string in the frontend. When the LLM
endpoint is configured, the dispatch returns the model output; otherwise it
falls back to a deterministic KB-grounded reply that still references real
sources.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from typing import AsyncIterator, List, Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.routers._work_history_helper import record_work_history
from app.services.qa_service import QAService

router = APIRouter(prefix="/api/v1/work", tags=["work"])


class DispatchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    goal: bool = False
    plan: bool = False
    computer_use: bool = False
    model: str = Field(default="default", max_length=64)
    permissions: List[str] = Field(default_factory=list, max_length=16)
    goal_title: Optional[str] = Field(default=None, max_length=256)
    # M5: sandbox mode (worktree | read-only)
    sandbox: Optional[str] = Field(default=None, max_length=16)
    # M7: explicit kb_id; lets dispatch pick defaultForKb from admin settings
    kb_id: Optional[str] = Field(default=None, max_length=64)
    # L1: operator-edited plan
    edited_plan: Optional[List[str]] = Field(default=None, max_length=16)


async def _sse_pack(payload: dict) -> bytes:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


async def _sse_stream_lines(text: str, *, chunk_chars: int = 18, delay: float = 0.025) -> AsyncIterator[bytes]:
    if not text:
        yield await _sse_pack({"type": "done", "answer": ""})
        return
    i = 0
    while i < len(text):
        end = min(i + chunk_chars, len(text))
        if end < len(text) and not text[end].isspace():
            back = text.rfind(" ", i, end)
            if back > i:
                end = back + 1
        yield await _sse_pack({"type": "token", "content": text[i:end]})
        i = end
        await asyncio.sleep(delay)


def _build_plan(question: str) -> List[str]:
    base = [
        f"Understand the request: \"{question[:60]}\"",
        "Gather relevant context (KB, web if permitted)",
        "Plan the execution and present a draft for review",
    ]
    if any(k in question.lower() for k in ("run", "test", "build", "deploy")):
        base.append("Execute commands and capture output")
    if any(k in question.lower() for k in ("fix", "edit", "change", "update", "refactor")):
        base.append("Apply edits and run targeted validation")
    base.append("Summarize results and surface any follow-ups")
    return base[:5]


def _active_tools(req: "DispatchRequest") -> List[str]:
    tools: List[str] = []
    if "read" in req.permissions:
        tools.append("read")
    if "edit" in req.permissions:
        tools.append("edit")
    if "run" in req.permissions:
        tools.append("terminal")
    if "web" in req.permissions:
        tools.append("browser")
    return tools


async def _compose_dispatch_answer(req: "DispatchRequest", db: Session) -> dict:
    """Build the full dispatch payload (same shape as the non-streaming endpoint)."""
    # v15-llm-config: look up the model's provider config from admin
    # settings, falling back to env vars. The apiKeyEnv on a ModelItem is
    # the *name* of an env var on the server; we resolve its value here so
    # the key itself never travels to the browser.
    from app.routers.settings_router import resolve_model_config, _pick_default_model_for_kb
    effective_model = req.model
    if (not effective_model or effective_model == "default") and req.kb_id:
        # M7: when the operator did not pick a specific model, fall back
        # to the admin-configured default for the active KB.
        effective_model = _pick_default_model_for_kb(db, req.kb_id) or "default"
    _model_cfg = resolve_model_config(db, effective_model)
    model_endpoint = _model_cfg["baseUrl"]
    model_name = _model_cfg["modelName"] or effective_model or "default"

    system_lines = [
        "You are Z-code, the enterprise knowledge agent.",
        f"Model: {model_name}",
    ]
    if req.goal_title:
        system_lines.append(f"Active goal: {req.goal_title}")
    if req.plan:
        system_lines.append("The user has Plan enabled; outline the steps you will take.")
    if req.computer_use:
        system_lines.append("Computer-Use is enabled; you may call terminal/browser tools.")
        # H4: when computer-use is on AND a sensitive permission
        # ('web', 'edit', or 'run') is granted, the dispatch asks the
        # operator to approve before any tool call. The frontend reads
        # this from the response and pops the InlineApprovalBar.
        if any(p in req.permissions for p in ("web", "edit", "run")):
            return {
                "answer": "",
                "confidence": 0.0,
                "model": model_name,
                "plan_steps": (req.edited_plan if (req.plan and req.edited_plan) else _build_plan(req.question)) if req.plan else [],
                "tools": _active_tools(req),
                "requires_approval": {
                    "tool": "computer_use",
                    "description": f"Computer-Use is enabled with the following permissions: {', '.join(req.permissions)}. Approve to allow tool calls.",
                    "detail": "web/edit/run tool execution",
                },
            }
    if req.permissions:
        system_lines.append(f"Granted permissions: {', '.join(req.permissions)}.")
    system_prompt = " \n".join(system_lines)

    if model_endpoint:
        protocol = _model_cfg.get("provider") or "openai-chat"
        if protocol == "anthropic-messages":
            # M6: Anthropic Messages API shape. The system prompt goes
            # to a top-level `system` field, only the user turn in
            # `messages`. Auth is x-api-key + anthropic-version.
            payload = {
                "model": model_name,
                "max_tokens": 1024,
                "system": system_prompt,
                "messages": [{"role": "user", "content": req.question}],
            }
            headers = {
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            if _model_cfg.get("apiKey"):
                headers["x-api-key"] = _model_cfg["apiKey"]
        else:
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": req.question},
                ],
                "temperature": 0.2,
            }
            headers = {}
            if _model_cfg.get("apiKey"):
                headers["Authorization"] = "Bearer " + _model_cfg["apiKey"]
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(model_endpoint, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
            if protocol == "anthropic-messages":
                answer = None
                content = (data or {}).get("content") or []
                if isinstance(content, list):
                    for blk in content:
                        if isinstance(blk, dict) and blk.get("type") == "text":
                            answer = (answer or "") + (blk.get("text") or "")
                if not answer:
                    answer = (data or {}).get("completion") or str(data)
            else:
                answer = None
                if isinstance(data, dict):
                    choices = data.get("choices") or []
                    if choices:
                        message = choices[0].get("message") or {}
                        answer = message.get("content")
                    if not answer:
                        answer = data.get("answer") or data.get("output") or data.get("text")
                if not answer:
                    answer = str(data)
        except Exception as _upstream_err:
            # v15-fallback: the admin configured a model but the upstream
            # is unreachable / unauthorized / timed out. Fall back to a
            # KB-grounded reply that names the configured model so the
            # operator knows what happened. The dispatch should always
            # return *something* dispatchable so the front-end can render.
            try:
                relevant = await QAService._search_knowledge_base(db, req.question, kb_id=None)
            except Exception:
                relevant = []
            if relevant:
                context = QAService._build_context(relevant)
                fallback_answer = (
                    f"Configured model `{model_name}` at `{model_endpoint}` is unavailable "
                    f"({type(_upstream_err).__name__}). Falling back to knowledge-base answer:\n\n"
                    f"{context}"
                )
                confidence = 0.55
            else:
                fallback_answer = (
                    f"Configured model `{model_name}` is unreachable ({type(_upstream_err).__name__}). "
                    f"No knowledge-base match either. Please check the provider URL and the "
                    f"`{_model_cfg.get('provider') or 'provider'}` configuration in Settings -> Models & Skills."
                )
                confidence = 0.0
            return {
                "answer": fallback_answer,
                "confidence": confidence,
                "model": model_name,
                "fallback_reason": str(_upstream_err)[:200],
                "plan_steps": (req.edited_plan if (req.plan and req.edited_plan) else _build_plan(req.question)) if req.plan else [],
                "tools": _active_tools(req) if req.computer_use else [],
            }
        answer = None
        if isinstance(data, dict):
            choices = data.get("choices") or []
            if choices:
                message = choices[0].get("message") or {}
                answer = message.get("content")
            if not answer:
                answer = data.get("answer") or data.get("output") or data.get("text")
        if not answer:
            answer = str(data)
        return {
            "answer": answer.strip(),
            "confidence": 0.9,
            "model": model_name,
            "plan_steps": (req.edited_plan if (req.plan and req.edited_plan) else _build_plan(req.question)) if req.plan else [],
            "tools": _active_tools(req) if req.computer_use else [],
        }

    relevant = await QAService._search_knowledge_base(db, req.question, kb_id=None)
    if not relevant:
        return {
            "answer": (
                f"I could not find a confident match in the knowledge base for: "
                f"\"{req.question[:120]}\".\n\nTry a more specific query, or ask "
                f"an admin to add relevant documents.\n\n"
                f"_No LLM endpoint configured; this is a templated answer._"
            ),
            "confidence": 0.0,
            "model": model_name,
            "_template_fallback": True,
            "plan_steps": (req.edited_plan if (req.plan and req.edited_plan) else _build_plan(req.question)) if req.plan else [],
            "tools": _active_tools(req) if req.computer_use else [],
        }
    context = QAService._build_context(relevant)
    match_count = len(relevant)
    top_score = relevant[0].get("score", 0) if relevant else 0
    confidence = round(min(0.55 + 0.07 * match_count + 0.05 * min(top_score, 1.0), 0.9), 2)
    answer = (
        f"Here is what I found for \"{req.question[:120]}\":\n\n"
        f"{context}\n\n"
        f"_(grounded in {match_count} chunk(s); top match score {top_score})_"
    )
    templated = not bool(_model_cfg.get("apiKey") and _model_cfg.get("baseUrl"))
    if templated:
        # I1: surface the templated origin so the operator does not
        # mistake a KB fallback for an LLM reply.
        answer += "\n\n_No LLM endpoint configured; this is a templated answer._"
    return {
        "answer": answer,
        "confidence": confidence,
        "model": model_name,
        "_template_fallback": templated,
        "plan_steps": (req.edited_plan if (req.plan and req.edited_plan) else _build_plan(req.question)) if req.plan else [],
        "tools": _active_tools(req) if req.computer_use else [],
    }


@router.post("/dispatch")
async def dispatch(req: DispatchRequest,
                   current_user=Depends(get_current_user),
                   db: Session = Depends(get_db)) -> dict:
    """Hand a task to the agent. Returns grounded answer + plan + tool context."""
    # v8-Gateway: intercept BEFORE any model call. Detection logs go to
    # the same audit table used by the admin dashboard.
    from app.services import model_gateway_service as _gw
    _gw_text = req.question
    if req.goal_title:
        _gw_text = f"{_gw_text}\n[goal: {req.goal_title}]"
    _inspection = _gw.inspect(
        db, _gw_text, source="work", user_id=str(current_user.id)
    )
    if not _inspection.allowed:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Blocked by model gateway",
                "reasons": _inspection.block_reasons,
                "detections": [d.to_dict() for d in _inspection.detections],
            },
        )
    full = await _compose_dispatch_answer(req, db)
    # v8-B12: persist this dispatch (used by WorkPage mount-restore)
    record_work_history(db, str(current_user.id), role='assistant',
                        question=req.question, answer=full.get('answer') or '',
                        plan_steps=full.get('plan_steps') or [],
                        tools=full.get('tools') or [],
                        model=full.get('model') or 'default',
                        goal_title=req.goal_title or '')
    return full


@router.post("/dispatch/stream")
async def dispatch_stream(req: DispatchRequest,
                          current_user=Depends(get_current_user),
                          db: Session = Depends(get_db)):
    """v8-B10: streaming variant of /work/dispatch. Emits SSE events:

        data: {"type":"token","content":"..."}   <- many of these
        data: {"type":"meta","plan_steps":[...],"tools":[...],"model":"..."}
        data: {"type":"done","answer":"...","confidence":0.9}
    """
    from app.services import model_gateway_service as _gw
    _gw_text = req.question
    if req.goal_title:
        _gw_text = f"{_gw_text}\n[goal: {req.goal_title}]"
    _inspection = _gw.inspect(
        db, _gw_text, source="work", user_id=str(current_user.id)
    )
    if not _inspection.allowed:
        async def _err():
            yield await _sse_pack({
                "type": "error",
                "code": 403,
                "message": "Blocked by model gateway",
                "reasons": _inspection.block_reasons,
                "detections": [d.to_dict() for d in _inspection.detections],
            })
        return StreamingResponse(_err(), media_type="text/event-stream")

    full = await _compose_dispatch_answer(req, db)

    # v28-history: persist streaming dispatch so analytics sees it too
    record_work_history(db, str(current_user.id), role="assistant",
        question=req.question, answer=full.get("answer") or "",
        plan_steps=full.get("plan_steps") or [],
        tools=full.get("tools") or [],
        model=req.model or "default",
        goal_title=req.goal_title or "")

    async def _gen():
        async for chunk in _sse_stream_lines(full.get("answer") or ""):
            yield chunk
        yield await _sse_pack({
            "type": "meta",
            "plan_steps": full.get("plan_steps") or [],
            "tools": full.get("tools") or [],
            "model": full.get("model"),
            "confidence": full.get("confidence") or 0.0,
        })
        yield await _sse_pack({
            "type": "done",
            "answer": full.get("answer") or "",
            "confidence": full.get("confidence") or 0.0,
        })
    return StreamingResponse(_gen(), media_type="text/event-stream")

