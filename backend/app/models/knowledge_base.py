# -*- coding: utf-8 -*-
"""Knowledge base data models."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, BigInteger, Integer, Text, JSON
from sqlalchemy.orm import relationship
from app.database.connection import Base


class KnowledgeBase(Base):
    """Knowledge base table - supports folder structure."""
    __tablename__ = "knowledge_bases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(200), nullable=False)
    description = Column(Text)
    owner_id = Column(String(36), ForeignKey("users.id"))
    parent_id = Column(String(36), ForeignKey("knowledge_bases.id"))
    type = Column(String(50), default="folder")  # folder, kb
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = relationship("User")
    parent = relationship("KnowledgeBase", remote_side=[id], backref="children")
    documents = relationship("Document", back_populates="knowledge_base", cascade="all, delete-orphan")


class Document(Base):
    """Document table."""
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    kb_id = Column(String(36), ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(500), nullable=False)
    file_path = Column(String(1000))
    file_type = Column(String(50))
    file_size = Column(BigInteger)
    status = Column(String(50), default="pending")  # pending, processing, indexed, error
    summary = Column(Text)
    keywords = Column(JSON)  # ["keyword1", "keyword2"]
    extra_metadata = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    knowledge_base = relationship("KnowledgeBase", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """Document chunk table."""
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    doc_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    embedding_id = Column(String(100))  # ChromaDB ID
    keywords = Column(JSON)  # ["keyword1", "keyword2"]
    created_at = Column(DateTime, default=datetime.utcnow)

    document = relationship("Document", back_populates="chunks")


class DocumentRelation(Base):
    """Document relation table - keyword cross-references."""
    __tablename__ = "document_relations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_doc_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    target_doc_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    relation_type = Column(String(50))  # keyword, reference, similar
    keywords = Column(JSON)  # ["keyword1", "keyword2"]
    created_at = Column(DateTime, default=datetime.utcnow)
