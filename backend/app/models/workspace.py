# -*- coding: utf-8 -*-
"""Workspace persistence models."""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, JSON
from app.database.connection import Base


class WorkspaceGoal(Base):
    __tablename__ = "workspace_goals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String(36), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    status = Column(String(32), default="active")
    summary = Column(Text)
    extra_metadata = Column("extra_metadata", JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class WorkspacePlan(Base):
    __tablename__ = "workspace_plans"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String(36), nullable=False, index=True)
    goal_id = Column(String(36), nullable=True)
    current_step = Column(Text)
    steps = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class WorkspaceSession(Base):
    __tablename__ = "workspace_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String(36), nullable=False, index=True)
    computer_use_status = Column(String(32), default="idle")
    active_tools = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
