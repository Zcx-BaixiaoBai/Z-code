# -*- coding: utf-8 -*-
"""QA history data model."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Float, JSON
from sqlalchemy.orm import relationship
from app.database.connection import Base


class QAHistory(Base):
    """QA history table."""
    __tablename__ = "qa_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    sources = Column(JSON)  # [{"doc_id": "...", "content": "..."}]
    confidence = Column(Float)
    kb_id = Column(String(36), ForeignKey("knowledge_bases.id"))
    feedback = Column(String(20))  # positive, negative, null
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="qa_history")
