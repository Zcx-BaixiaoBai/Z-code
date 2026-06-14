# -*- coding: utf-8 -*-
"""QA API router."""
import asyncio
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from typing import List, Optional

from app.database.connection import get_db
from app.services.qa_service import QAService
from app.routers.auth_router import get_current_user

router = APIRouter(prefix="/api/v1/qa", tags=["QA"])


class AskRequest(BaseModel):
    question: str
    kb_id: Optional[uuid.UUID] = None

    @field_validator("question")
    @classmethod
    def _v_question(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("question must not be empty")
        return v


VALID_FEEDBACK = {"positive", "negative", "neutral"}


class FeedbackRequest(BaseModel):
    feedback: str  # positive | negative | neutral


async def _sse_pack(payload: dict) -> bytes:
    """Encode one SSE event. Format: `data: <json>\\n\\n`."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


async def _stream_answer(answer: str, sources: list, confidence: float, history_id: str, *, chunk_chars: int = 18, delay: float = 0.025):
    """Yield the answer in small chunks as Server-Sent Events.

    Tokens arrive every `delay` seconds so the operator sees real "typing"
    without making the call feel sluggish. The final event is type=done
    and carries the metadata (sources, confidence, history_id)."""
    if not answer:
        yield await _sse_pack({"type": "done", "answer": "", "sources": sources, "confidence": confidence, "history_id": history_id})
        return
    i = 0
    while i < len(answer):
        # Respect word boundaries where possible
        end = min(i + chunk_chars, len(answer))
        if end < len(answer) and not answer[end].isspace():
            # back off to the next space within the chunk
            back = answer.rfind(" ", i, end)
            if back > i:
                end = back + 1
        chunk = answer[i:end]
        i = end
        yield await _sse_pack({"type": "token", "content": chunk})
        await asyncio.sleep(delay)
    yield await _sse_pack({"type": "done", "answer": answer, "sources": sources, "confidence": confidence, "history_id": history_id})


@router.post("/ask")
async def ask_question(request: AskRequest,
                       current_user=Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Submit a question."""
    # v8-Gateway: inspect the prompt before talking to the model.
    from app.services import model_gateway_service as _gw
    _inspection = _gw.inspect(
        db,
        request.question,
        source="qa",
        user_id=str(current_user.id),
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
    result = await QAService.ask_question(
        db, str(current_user.id), request.question, str(request.kb_id) if request.kb_id else None
    )
    return result


@router.post("/ask/stream")
async def ask_question_stream(request: AskRequest,
                              current_user=Depends(get_current_user),
                              db: Session = Depends(get_db)):
    """v8-B10: streaming variant of /qa/ask. Returns text/event-stream.

    The frontend connects with `fetch` + `ReadableStream` (POST + body is
    not supported by EventSource) and appends each `token` event to the
    answer bubble. The final `done` event carries the same payload as
    the non-streaming /ask response.
    """
    from app.services import model_gateway_service as _gw
    _inspection = _gw.inspect(
        db,
        request.question,
        source="qa",
        user_id=str(current_user.id),
    )
    if not _inspection.allowed:
        # Surface the block as a single SSE error event so the consumer
        # can show a useful message instead of an empty stream.
        async def _err():
            yield await _sse_pack({
                "type": "error",
                "code": 403,
                "message": "Blocked by model gateway",
                "reasons": _inspection.block_reasons,
                "detections": [d.to_dict() for d in _inspection.detections],
            })
        return StreamingResponse(_err(), media_type="text/event-stream")
    result = await QAService.ask_question(
        db, str(current_user.id), request.question, str(request.kb_id) if request.kb_id else None
    )
    gen = _stream_answer(
        result.get("answer") or "",
        result.get("sources") or [],
        result.get("confidence") or 0.0,
        result.get("history_id") or "",
    )
    return StreamingResponse(gen, media_type="text/event-stream")


@router.get("/history")
async def get_history(current_user=Depends(get_current_user),
                      db: Session = Depends(get_db)):
    """Get QA history."""
    history = QAService.get_user_history(db, str(current_user.id))
    return [{
        "id": str(h.id),
        "question": h.question,
        "answer": h.answer,
        "sources": h.sources,
        "confidence": h.confidence,
        "feedback": h.feedback,
        "created_at": h.created_at.isoformat()
    } for h in history]


@router.post("/history/{history_id}/feedback")
async def submit_feedback(history_id: str,
                          request: FeedbackRequest,
                          current_user=Depends(get_current_user),
                          db: Session = Depends(get_db)):
    """Submit feedback for a QA answer."""
    if request.feedback not in VALID_FEEDBACK:
        raise HTTPException(status_code=422, detail=f"feedback must be one of {sorted(VALID_FEEDBACK)}")
    success = QAService.submit_feedback(db, history_id, request.feedback)

    if not success:
        raise HTTPException(status_code=404, detail="History not found")
    return {"message": "feedback recorded"}
