# -*- coding: utf-8 -*-
"""Remote KB proxy router for the Z-code frontend."""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
from app.routers.auth_router import get_current_user
from app.services.remote_kb_service import remote_kb, RemoteKBError
from app.services.settings_service import SettingsService
from sqlalchemy.orm import Session
from app.database.connection import get_db

router = APIRouter(prefix="/api/v1/remote-kb", tags=["remote-kb"])

class StatusResponse(BaseModel):
    configured: bool
    base_url: str = ""
    health: Optional[str] = None
    error: Optional[str] = None

class KBSummary(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    type: str
    doc_count: int = 0

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=10, ge=1, le=50)
    kb_ids: Optional[List[str]] = None

class SearchHit(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    kb_id: str
    score: float
    snippet: str
    keywords: Optional[str] = None

class SearchResponse(BaseModel):
    query: str
    total: int
    results: List[SearchHit]

class DocumentResponse(BaseModel):
    id: str
    kb_id: str
    title: str
    source: Optional[str] = None
    content: str
    file_type: Optional[str] = None
    size_bytes: Optional[int] = None

def _ensure_configured():
    if not remote_kb.is_configured():
        raise HTTPException(status_code=503, detail="Remote KB API not configured.")

def _apply_settings_to_client(db):
    import os
    env_url = os.getenv("KB_API_URL", "").strip()
    env_token = os.getenv("KB_API_TOKEN", "").strip()
    if env_url and env_token:
        if not remote_kb.is_configured():
            remote_kb.configure(env_url, env_token)
        return
    try:
        s = SettingsService.get_admin_settings(db) or {}
    except Exception:
        s = {}
    base = (s.get("kb_api_url") or "").strip()
    token = (s.get("kb_api_token") or "").strip()
    if base and token and not remote_kb.is_configured():
        remote_kb.configure(base, token)

@router.get("/status", response_model=StatusResponse)
async def status(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _apply_settings_to_client(db)
    if not remote_kb.is_configured():
        return StatusResponse(configured=False)
    try:
        h = await remote_kb.health()
        return StatusResponse(configured=True, base_url=remote_kb.base_url, health=h.get("status"))
    except Exception as e:
        return StatusResponse(configured=True, base_url=remote_kb.base_url, health="degraded", error=str(e))

@router.get("/kbs", response_model=List[KBSummary])
async def list_kbs(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _apply_settings_to_client(db)
    _ensure_configured()
    try:
        rows = await remote_kb.list_kbs()
        return [KBSummary(**r) for r in rows]
    except RemoteKBError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _apply_settings_to_client(db)
    _ensure_configured()
    try:
        results = await remote_kb.search(req.query, top_k=req.top_k, kb_ids=req.kb_ids)
        return SearchResponse(query=req.query, total=len(results), results=[SearchHit(**r) for r in results])
    except RemoteKBError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/documents/{doc_id}", response_model=DocumentResponse)
async def get_document(doc_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    _apply_settings_to_client(db)
    _ensure_configured()
    try:
        doc = await remote_kb.get_document(doc_id)
        return DocumentResponse(**doc)
    except RemoteKBError as e:
        raise HTTPException(status_code=502, detail=str(e))
