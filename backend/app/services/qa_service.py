# -*- coding: utf-8 -*-
"""QA service backed by LLM-wiki style retrieval."""
from __future__ import annotations

import os
import re
from typing import Dict, List
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.qa_history import QAHistory
import httpx
from app.models.knowledge_base import Document, DocumentChunk


# Source preview length. Keep the full text available so the UI can show
# "Read more" without an extra round trip; we only truncate for the inline
# badge in the answer. Bumped from 200 (TEST_REPORT_v2 #18) to give users
# enough context to judge the source.
SOURCE_PREVIEW_CHARS = 1000


class QAService:
    @staticmethod
    async def ask_question(db: Session, user_id: str, question: str, kb_id: str | None = None) -> Dict:
        question = (question or '').strip()
        if not question:
            return {"answer": "Please ask a non-empty question.", "sources": [], "confidence": 0.0, "history_id": None}
        relevant_chunks = await QAService._search_knowledge_base(db, question, kb_id)
        context = QAService._build_context(relevant_chunks)
        answer_result = await QAService._generate_answer(question, context, relevant_chunks)
        sources = [
            {
                "doc_id": str(c.get("doc_id", "")),
                "content": c.get("content", ""),
                "preview": c.get("content", "")[:SOURCE_PREVIEW_CHARS],
                "score": c.get("score", 0),
                "chunk_id": c.get("chunk_id", ""),
            }
            for c in relevant_chunks[:3]
        ]

        history = QAHistory(
            id=str(__import__("uuid").uuid4()),
            user_id=str(user_id),
            question=question,
            answer=answer_result["answer"],
            sources=sources,
            confidence=answer_result["confidence"],
            kb_id=str(kb_id) if kb_id else None,
        )
        db.add(history)
        db.commit()

        return {
            "answer": answer_result["answer"],
            "sources": sources,
            "confidence": answer_result["confidence"],
            "history_id": str(history.id),
        }

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        if not text:
            return []
        return [p.lower() for p in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", text)]

    @staticmethod
    def _score_chunk(question_tokens, chunk_content, chunk_keywords, doc_title="") -> float:
        if not question_tokens:
            return 0.0
        text_tokens = QAService._tokenize(chunk_content or "")
        text_set = set(text_tokens)
        denom = max(len(text_tokens), 1)
        base = 0.0
        for qt in question_tokens:
            if qt in text_set:
                tf = text_tokens.count(qt)
                base += (1 + (tf - 1) * 0.25) / (denom ** 0.5)
        keyword_set = {k.lower() for k in (chunk_keywords or []) if isinstance(k, str)}
        kw_hits = sum(1 for qt in question_tokens if qt in keyword_set)
        title_tokens = QAService._tokenize(doc_title or "")
        title_hits = sum(1 for qt in question_tokens if qt in title_tokens)
        return base + 0.4 * kw_hits + 0.6 * title_hits

    @staticmethod
    async def _search_knowledge_base(db: Session, query: str, kb_id: str | None = None, top_k: int = 5) -> List[Dict]:
        question_tokens = QAService._tokenize(query)
        if not question_tokens:
            return []
        from sqlalchemy import or_
        like_clauses = [DocumentChunk.content.ilike(f"%{qt}%") for qt in question_tokens[:20]]
        q = db.query(DocumentChunk).join(Document, DocumentChunk.doc_id == Document.id)
        if like_clauses:
            q = q.filter(or_(*like_clauses))
        if kb_id:
            q = q.filter(Document.kb_id == kb_id)
        candidates = q.limit(200).all()
        scored = []
        for chunk in candidates:
            doc_title = chunk.document.title if getattr(chunk, 'document', None) else ""
            score = QAService._score_chunk(question_tokens, chunk.content, chunk.keywords, doc_title)
            if score > 0:
                scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "chunk_id": str(chunk.id),
                "doc_id": str(chunk.doc_id),
                "content": chunk.content,
                "keywords": chunk.keywords or [],
                "score": round(score, 4),
            }
            for score, chunk in scored[:top_k]
        ]
    @staticmethod
    def _build_context(chunks: List[Dict]) -> str:
        if not chunks:
            return "No relevant knowledge base content found."

        parts = ["Relevant knowledge base content:\n"]
        for i, chunk in enumerate(chunks, 1):
            parts.append(f"{i}. {chunk['content'][:500]}")
        return "\n".join(parts)

    @staticmethod
    async def _generate_answer(question: str, context: str, relevant_chunks: List[Dict] | None = None) -> Dict:
        from app.routers.settings_router import resolve_model_config
        # _generate_answer is currently called without a Session; fall back
        # to env-var-based config in that case. The router endpoints supply
        # a Session and use their own LLM dispatch path.
        try:
            from app.database.connection import SessionLocal
            with SessionLocal() as _s:
                _cfg = resolve_model_config(_s, "default")
        except Exception:
            _cfg = {
                "baseUrl": os.getenv("LLM_WIKI_ENDPOINT", "").strip(),
                "apiKey":  os.getenv("LLM_WIKI_API_KEY", "").strip(),
                "modelName": os.getenv("LLM_WIKI_MODEL", "").strip() or "default",
            }
        model_endpoint = _cfg["baseUrl"]
        model_name = _cfg["modelName"] or "default"

        if model_endpoint:
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": "You are an enterprise knowledge assistant. Answer using the supplied knowledge context when available. If the context is insufficient, say so clearly and ask a focused follow-up."},
                    {"role": "user", "content": f"Question: {question}\n\nKnowledge context:\n{context}"},
                ],
                "temperature": 0.2,
            }
            headers = {}
            if _cfg.get("apiKey"):
                headers["Authorization"] = "Bearer " + _cfg["apiKey"]
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(model_endpoint, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()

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
            return {"answer": answer.strip(), "confidence": 0.92}

        if "No relevant" in context:
            answer = (
                f"I could not find a confident match in the knowledge base for: \"{question[:120]}\"\n\n"
                f"Try a more specific query, or ask an admin to add relevant documents."
            )
            return {"answer": answer, "confidence": 0.0}

        relevant_chunks = relevant_chunks or []
        match_count = len(relevant_chunks)
        top_score = relevant_chunks[0].get("score", 0) if relevant_chunks else 0
        confidence = round(min(0.55 + 0.07 * match_count + 0.05 * min(top_score, 1.0), 0.9), 2)
        answer = (
            f"Here is what I found in the knowledge base for \"{question[:120]}\":\n\n"
            f"{context}\n\n"
            f"_(grounded in {match_count} chunk(s); top match score {top_score})_"
        )
        return {"answer": answer, "confidence": confidence}

    @staticmethod
    def get_user_history(db: Session, user_id: str, limit: int = 50) -> List[QAHistory]:
        """v9-B9: return recent QA history for the given user, newest first.

        QAPage calls this after a streamed ask to refresh the history sidebar
        and on mount to restore the visible thread. Limit is clamped to 200
        so a fresh load does not pull megabytes of rows.
        """
        from sqlalchemy import desc as _desc
        safe_limit = max(1, min(int(limit or 50), 200))
        return (
            db.query(QAHistory)
            .filter(QAHistory.user_id == str(user_id))
            .order_by(_desc(QAHistory.created_at))
            .limit(safe_limit)
            .all()
        )

    @staticmethod
    def submit_feedback(db: Session, history_id: str, feedback: str) -> bool:
        """Persist user feedback for a QA history entry. Returns True on success."""
        history = db.query(QAHistory).filter(QAHistory.id == history_id).first()
        if not history:
            return False
        history.feedback = feedback
        db.commit()
        return True
