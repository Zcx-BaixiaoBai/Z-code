# -*- coding: utf-8 -*-
"""User and permission data models."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, BigInteger, JSON
from sqlalchemy.orm import relationship
from app.database.connection import Base


class Identity(Base):
    """Identity table - permission set."""
    __tablename__ = "identities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    permissions = relationship("Permission", back_populates="identity", cascade="all, delete-orphan")
    users = relationship("User", back_populates="identity")


class Permission(Base):
    """Permission table."""
    __tablename__ = "permissions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    identity_id = Column(String(36), ForeignKey("identities.id", ondelete="CASCADE"), nullable=False)
    resource_type = Column(String(50), nullable=False)  # kb, skill, mcp, plugin, model, token
    resource_id = Column(String(100))  # Resource ID, NULL means all
    actions = Column(JSON, nullable=False)  # ["read", "write", "manage"]
    created_at = Column(DateTime, default=datetime.utcnow)

    identity = relationship("Identity", back_populates="permissions")


class User(Base):
    """User table."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(100))
    email = Column(String(200))
    identity_id = Column(String(36), ForeignKey("identities.id"))
    token_limit = Column(BigInteger, default=0)  # Token limit, 0 means unlimited
    token_used = Column(BigInteger, default=0)   # Tokens used
    is_active = Column(String(1), default="1")   # 1=active, 0=disabled
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    identity = relationship("Identity", back_populates="users")
    qa_history = relationship("QAHistory", back_populates="user")
