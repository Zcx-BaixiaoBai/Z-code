# -*- coding: utf-8 -*-
"""I2: per-user work session persistence.

A session is a labelled thread anchored on the sidebar. The operator
opens a session from the sidebar with a unique id; the WorkPage
reads /api/v1/work/sessions/{id} on mount and POSTs back the
goal_title as the operator edits it. The session is also the parent
of any WorkHistoryItem rows tagged with the same session_id.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, JSON
from app.database.connection import Base


class WorkSession(Base):
    __tablename__ = "work_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String(36), nullable=False, index=True)
    # Slug the operator sees in the sidebar, e.g. "Find engineering content".
    title = Column(String(256), default="")
    # Initial goal that opened the session, kept verbatim.
    initial_goal = Column(Text, default="")
    # Free-form metadata (color, icon, pinned, etc.). Reserved for future.
    meta = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
