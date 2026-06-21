# -*- coding: utf-8 -*-
"""v8-B12: per-user work conversation history.

Each row captures one (user, question, answer, plan_steps, tools) tuple
emitted by /work/dispatch. The WorkPage fetches recent rows on mount to
restore the visible thread so a page reload no longer wipes state.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, JSON, Integer
from app.database.connection import Base


class WorkHistoryItem(Base):
    __tablename__ = "work_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String(36), nullable=False, index=True)
    role = Column(String(16), nullable=False, default="assistant")  # user | assistant
    question = Column(Text, default="")
    answer = Column(Text, default="")
    plan_steps = Column(JSON)
    tools = Column(JSON)
    model = Column(String(64), default="default")
    goal_title = Column(String(256), default="")
    # I2: optional FK to a WorkSession; non-indexed so existing rows are fine.
    session_id = Column(String(36), default="", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
