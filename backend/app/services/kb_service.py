# -*- coding: utf-8 -*-
"""Knowledge base management service."""
from __future__ import annotations

import os
import re
import uuid
from typing import Dict, List

from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.knowledge_base import KnowledgeBase, Document, DocumentChunk, DocumentRelation


class KnowledgeBaseService:
    SUPPORTED_TYPES = {
        ".pdf": "pdf",
        ".doc": "word",
        ".docx": "word",
        ".txt": "text",
        ".md": "markdown",
        ".html": "html",
        ".htm": "html",
        ".csv": "csv",
        ".json": "json",
    }

    @staticmethod
    def create_kb(db: Session, name: str, owner_id: str,
                  description: str = None, parent_id: str = None) -> KnowledgeBase:
        kb = KnowledgeBase(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            owner_id=str(owner_id),
            parent_id=str(parent_id) if parent_id else None,
            type="folder" if parent_id else "kb",
        )
        db.add(kb)
        db.commit()
        db.refresh(kb)
        return kb

    @staticmethod
    def get_kb_tree(db: Session, owner_id: str = None) -> List[Dict]:
        query = db.query(KnowledgeBase)
        if owner_id:
            query = query.filter(KnowledgeBase.owner_id == str(owner_id))
        kbs = query.all()
        return KnowledgeBaseService._build_tree(kbs, None)

    @staticmethod
    def _build_tree(kbs: List[KnowledgeBase], parent_id: str | None) -> List[Dict]:
        tree = []
        for kb in kbs:
            if str(kb.parent_id) == parent_id or (parent_id is None and kb.parent_id is None):
                node = {
                    "id": str(kb.id),
                    "name": kb.name,
                    "type": kb.type,
                    "description": kb.description,
                    "children": KnowledgeBaseService._build_tree(kbs, str(kb.id)),
                }
                tree.append(node)
        return tree

    @staticmethod
    def move_kb(db: Session, kb_id: str, new_parent_id: str = None) -> bool:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        if kb:
            kb.parent_id = str(new_parent_id) if new_parent_id else None
            db.commit()
            return True
        return False

    @staticmethod
    def rename_kb(db: Session, kb_id: str, new_name: str) -> bool:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        if kb:
            kb.name = new_name
            db.commit()
            return True
        return False

    @staticmethod
    def delete_kb(db: Session, kb_id: str) -> bool:
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        if kb:
            db.delete(kb)
            db.commit()
            return True
        return False

    @staticmethod
    def add_document(db: Session, kb_id: str, title: str,
                     file_path: str = None, file_type: str = None,
                     file_size: int = None) -> Document:
        doc = Document(
            id=str(uuid.uuid4()),
            kb_id=str(kb_id),
            title=title,
            file_path=file_path,
            file_type=file_type,
            file_size=file_size,
            status="pending",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    @staticmethod
    def reprocess_document(db: Session, doc_id: str, content: str, chunk_size: int = 500) -> bool:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return False

        doc.status = "processing"
        db.commit()

        try:
            for chunk in db.query(DocumentChunk).filter(DocumentChunk.doc_id == doc_id).all():
                db.delete(chunk)

            chunks = KnowledgeBaseService._split_content(content, chunk_size)
            for i, chunk_content in enumerate(chunks):
                db.add(
                    DocumentChunk(
                        id=str(uuid.uuid4()),
                        doc_id=doc_id,
                        chunk_index=i,
                        content=chunk_content,
                        keywords=KnowledgeBaseService._extract_keywords(chunk_content),
                    )
                )

            doc.status = "indexed"
            doc.summary = (content[:197] + "...") if len(content) > 200 else content
            doc.keywords = KnowledgeBaseService._extract_keywords(content)
            db.commit()
            return True
        except Exception:
            doc.status = "error"
            db.commit()
            return False

    @staticmethod
    def _split_content(content: str, chunk_size: int) -> List[str]:
        chunks = []
        current = ""
        for para in content.split("\n\n"):
            if len(current) + len(para) > chunk_size:
                if current:
                    chunks.append(current.strip())
                current = para
            else:
                current += "\n\n" + para
        if current:
            chunks.append(current.strip())
        return chunks

    @staticmethod
    def _extract_keywords(text: str) -> List[str]:
        words = re.findall(r"[\w\u4e00-\u9fff]+", text)
        seen = set()
        keywords = []
        for word in words:
            if len(word) > 1 and word not in seen:
                seen.add(word)
                keywords.append(word)
        return keywords[:12]

    @staticmethod
    def update_document_keywords(db: Session, doc_id: str, keywords: List[str]) -> bool:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if doc:
            doc.keywords = keywords
            db.commit()
            return True
        return False

    @staticmethod
    def add_relation(db: Session, source_doc_id: str, target_doc_id: str,
                     relation_type: str, keywords: List[str] = None) -> DocumentRelation:
        relation = DocumentRelation(
            id=str(uuid.uuid4()),
            source_doc_id=str(source_doc_id),
            target_doc_id=str(target_doc_id),
            relation_type=relation_type,
            keywords=keywords,
        )
        db.add(relation)
        db.commit()
        db.refresh(relation)
        return relation

    @staticmethod
    def delete_relation(db: Session, relation_id: str) -> bool:
        row = db.query(DocumentRelation).filter(DocumentRelation.id == relation_id).first()
        if row:
            db.delete(row)
            db.commit()
            return True
        return False

    @staticmethod
    def get_document_detail(db: Session, doc_id: str) -> Dict | None:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            return None

        relations = []
        for rel in db.query(DocumentRelation).filter(
            (DocumentRelation.source_doc_id == doc_id) | (DocumentRelation.target_doc_id == doc_id)
        ).all():
            related_id = str(rel.target_doc_id if str(rel.source_doc_id) == doc_id else rel.source_doc_id)
            related = db.query(Document).filter(Document.id == related_id).first()
            relations.append({
                "id": str(rel.id),
                "relation_type": rel.relation_type,
                "keywords": rel.keywords,
                "related_doc_id": related_id,
                "related_title": related.title if related else None,
            })

        return {
            "id": str(doc.id),
            "kb_id": str(doc.kb_id),
            "title": doc.title,
            "file_type": doc.file_type,
            "file_size": doc.file_size,
            "status": doc.status,
            "summary": doc.summary,
            "keywords": doc.keywords,
            "created_at": doc.created_at.isoformat(),
            "updated_at": doc.updated_at.isoformat(),
            "chunk_count": len(doc.chunks) if doc.chunks else 0,
            "relations": relations,
        }

    @staticmethod
    def search_documents(db: Session, query: str, kb_id: str = None) -> List[Document]:
        query_obj = db.query(Document)
        if kb_id:
            query_obj = query_obj.filter(Document.kb_id == kb_id)
        query_obj = query_obj.filter(Document.title.ilike(f"%{query}%"))
        return query_obj.limit(20).all()

    @staticmethod
    def get_document_chunks(db: Session, doc_id: str) -> List[DocumentChunk]:
        return db.query(DocumentChunk).filter(DocumentChunk.doc_id == doc_id).order_by(DocumentChunk.chunk_index).all()

    @staticmethod
    def get_related_documents(db: Session, doc_id: str) -> List[Dict]:
        relations = db.query(DocumentRelation).filter(
            (DocumentRelation.source_doc_id == doc_id) | (DocumentRelation.target_doc_id == doc_id)
        ).all()

        related = []
        for rel in relations:
            related_id = str(rel.target_doc_id if str(rel.source_doc_id) == doc_id else rel.source_doc_id)
            doc = db.query(Document).filter(Document.id == related_id).first()
            if doc:
                related.append({
                    "id": str(doc.id),
                    "title": doc.title,
                    "relation_type": rel.relation_type,
                    "keywords": rel.keywords,
                })
        return related
