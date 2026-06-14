# -*- coding: utf-8 -*-
"""Knowledge base API router."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from typing import List, Optional

import os
from app.database.connection import get_db
from app.routers.auth_router import get_current_user
from app.services.kb_service import KnowledgeBaseService

router = APIRouter(prefix="/api/v1/kb", tags=["knowledge-base"])


def _check_kb_write(db, user, action: str = "write") -> None:
    from app.services.auth_service import AuthService
    if not AuthService.check_permission(db, str(user.id), "kb", action):
        raise HTTPException(status_code=403, detail="No permission to modify knowledge base")


class CreateKBRequest(BaseModel):
    name: str
    description: Optional[str] = None
    parent_id: Optional[str] = None


class UpdateKeywordsRequest(BaseModel):
    # TEST_REPORT_v3 #13: cap lives on the schema so OpenAPI documents it and
    # the router can stop re-implementing the same check.
    keywords: List[str] = Field(default_factory=list, max_length=64)

    @field_validator("keywords")
    @classmethod
    def _v_keywords(cls, v: List[str]) -> List[str]:
        for kw in v:
            if not isinstance(kw, str):
                raise ValueError("keyword must be a string")
            if len(kw) > 64:
                raise ValueError("keyword too long (max 64)")
        return v


class AddRelationRequest(BaseModel):
    target_doc_id: str
    relation_type: str
    keywords: Optional[List[str]] = None


@router.post("/")
async def create_kb(request: CreateKBRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    kb = KnowledgeBaseService.create_kb(db, request.name, str(current_user.id), request.description, request.parent_id)
    return {"id": str(kb.id), "name": kb.name, "type": kb.type, "message": "created"}


@router.get("/tree")
async def get_kb_tree(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"tree": KnowledgeBaseService.get_kb_tree(db, str(current_user.id))}


@router.put("/{kb_id}/move")
async def move_kb(kb_id: str, new_parent_id: str = None, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    if not KnowledgeBaseService.move_kb(db, kb_id, new_parent_id):
        raise HTTPException(status_code=404, detail="KB node not found")
    return {"message": "moved"}


@router.put("/{kb_id}/rename")
async def rename_kb(kb_id: str, new_name: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    if not KnowledgeBaseService.rename_kb(db, kb_id, new_name):
        raise HTTPException(status_code=404, detail="KB node not found")
    return {"message": "renamed"}


@router.delete("/{kb_id}")
async def delete_kb(kb_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    if not KnowledgeBaseService.delete_kb(db, kb_id):
        raise HTTPException(status_code=404, detail="KB node not found")
    return {"message": "deleted"}


@router.post("/{kb_id}/upload")
async def upload_document(kb_id: str, request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    # TEST_REPORT_v3 #W-7: permission check MUST run before any body parsing so
    # that an unauthorized user gets 403 (not 422 "Field required: file").
    _check_kb_write(db, current_user)

    form = await request.form()
    file = form.get("file")
    if file is None or not hasattr(file, "filename"):
        raise HTTPException(status_code=422, detail="file is required")
    import os
    import re as _re
    import uuid as _uuid
    raw_name = os.path.basename(file.filename or "")
    safe_name = _re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name).strip("._")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Invalid filename")
    file_ext = os.path.splitext(safe_name)[1].lower()
    file_type = KnowledgeBaseService.SUPPORTED_TYPES.get(file_ext)
    if not file_type:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_ext}")

    content = await file.read()
    file_size = len(content)
    max_size = int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))
    if file_size > max_size:
        raise HTTPException(status_code=413, detail=f"File too large (max {max_size} bytes)")

    stored_name = f"{_uuid.uuid4().hex[:8]}_{safe_name}"
    file_path = os.path.join("uploads", kb_id, stored_name)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "wb") as f:
        f.write(content)

    doc = KnowledgeBaseService.add_document(db, kb_id, safe_name, file_path, file_type, file_size)
    text_content = content.decode("utf-8", errors="ignore")
    KnowledgeBaseService.reprocess_document(db, str(doc.id), text_content)

    return {"id": str(doc.id), "title": doc.title, "status": "processing", "message": "uploaded"}


@router.get("/{kb_id}/documents")
async def list_documents(kb_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.models.knowledge_base import Document

    documents = db.query(Document).filter(Document.kb_id == kb_id).all()
    return [
        {
            "id": str(d.id),
            "title": d.title,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "status": d.status,
            "summary": d.summary,
            "keywords": d.keywords,
            "created_at": d.created_at.isoformat(),
        }
        for d in documents
    ]


@router.get("/documents/{doc_id}")
async def get_document_detail(doc_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    detail = KnowledgeBaseService.get_document_detail(db, doc_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Document not found")
    return detail


@router.put("/documents/{doc_id}/keywords")
async def update_keywords(doc_id: str, request: UpdateKeywordsRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    cleaned = []
    seen = set()
    for kw in (request.keywords or []):
        if not isinstance(kw, str):
            raise HTTPException(status_code=422, detail="keyword must be a string")
        v = kw.strip()
        if not v:
            continue
        if len(v) > 64:
            raise HTTPException(status_code=422, detail="keyword too long (max 64)")
        k = v.lower()
        if k in seen:
            continue
        seen.add(k)
        cleaned.append(v)
        if len(cleaned) >= 64:
            break
    if not KnowledgeBaseService.update_document_keywords(db, doc_id, cleaned):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": "keywords updated", "count": len(cleaned)}


@router.post("/documents/{doc_id}/relations")
async def add_relation(doc_id: str, request: AddRelationRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    if str(doc_id) == str(request.target_doc_id):
        raise HTTPException(status_code=422, detail="A document cannot relate to itself")
    if not request.relation_type or not isinstance(request.relation_type, str) or len(request.relation_type) > 64:
        raise HTTPException(status_code=422, detail="relation_type must be a non-empty string (max 64)")
    relation = KnowledgeBaseService.add_relation(db, doc_id, request.target_doc_id, request.relation_type, request.keywords)
    return {"id": str(relation.id), "message": "relation added"}


@router.delete("/relations/{relation_id}")
async def delete_relation(relation_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    if not KnowledgeBaseService.delete_relation(db, relation_id):
        raise HTTPException(status_code=404, detail="Relation not found")
    return {"message": "relation removed"}


@router.get("/documents/{doc_id}/related")
async def get_related_documents(doc_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"related": KnowledgeBaseService.get_related_documents(db, doc_id)}


@router.get("/search")
async def search_documents(query: str = Query(..., min_length=1), kb_id: Optional[str] = None, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    documents = KnowledgeBaseService.search_documents(db, query, kb_id)
    return [{"id": str(d.id), "title": d.title, "file_type": d.file_type, "status": d.status} for d in documents]

@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    from app.models.knowledge_base import Document
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    db.delete(doc)
    db.commit()
    return {"message": "deleted"}


@router.post("/documents/{doc_id}/reprocess")
async def reprocess_document(doc_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    _check_kb_write(db, current_user)
    detail = KnowledgeBaseService.get_document_detail(db, doc_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = None
    from app.models.knowledge_base import Document
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if doc and doc.file_path and os.path.exists(doc.file_path):
        with open(doc.file_path, 'rb') as f:
            text_content = f.read().decode('utf-8', errors='ignore')
    else:
        text_content = detail.get('summary') or detail.get('title') or ''

    if not KnowledgeBaseService.reprocess_document(db, doc_id, text_content):
        raise HTTPException(status_code=422, detail="Reprocess failed")

    return {"message": "reprocessed"}


