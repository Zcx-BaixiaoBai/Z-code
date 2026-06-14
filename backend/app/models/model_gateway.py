# -*- coding: utf-8 -*-
"""Model gateway data models.

Two tables back the gateway:

* `gateway_keywords` stores the user-configured recognition patterns.
  Each row carries:
    - `name`        : operator-facing label
    - `patterns`    : JSON list of substrings / regexes to detect
    - `intercept`   : if True, blocks model calls when matched; if False,
                      records a "pass-through detection"
    - `semantic`    : if True, runs the contextual (token-overlap) check
                      on the surrounding prompt in addition to the exact
                      substring match
    - `context_window` : number of tokens to consider on each side of an
                      exact hit when evaluating semantic context
    - `enabled`     : master switch; disabled keywords never match

* `gateway_detections` is the append-only audit log. Every match (exact or
  semantic) inserts one row that records:
    - `keyword_id`   : which keyword matched
    - `detection_type`: "exact" | "semantic"
    - `intercepted`  : whether the gateway blocked the call as a result
    - `source`       : "qa" | "work" | "settings.test" | ...
    - `matched_text` : snippet of the matched portion
    - `context_excerpt` : snippet of the surrounding context (semantic only)
    - `user_id`      : who triggered the call
    - `created_at`   : when the detection happened

Aggregate metrics (per-keyword detection_count, semantic_count,
interception_count, interception_rate) are derived from this table at read
time so we never get out of sync.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, Integer, Float, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database.connection import Base


class GatewayKeyword(Base):
    __tablename__ = "gateway_keywords"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(120), nullable=False)
    description = Column(Text, default="")
    # JSON list of strings. Each entry is a case-insensitive substring or
    # a `re:pattern` for a real regex.
    patterns = Column(JSON, nullable=False, default=list)
    intercept = Column(Integer, nullable=False, default=1)  # 0/1 for SQLite friendliness
    semantic = Column(Integer, nullable=False, default=0)
    context_window = Column(Integer, nullable=False, default=24)
    enabled = Column(Integer, nullable=False, default=1)
    # Optional action tag (informational): "warn" | "block" | "redact" | "audit"
    action = Column(String(32), nullable=False, default="block")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    detections = relationship("GatewayDetection", back_populates="keyword", cascade="all, delete-orphan")

    @property
    def is_intercept(self) -> bool:
        return bool(self.intercept)

    @property
    def is_semantic(self) -> bool:
        return bool(self.semantic)

    @property
    def is_enabled(self) -> bool:
        return bool(self.enabled)


class GatewayDetection(Base):
    __tablename__ = "gateway_detections"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    keyword_id = Column(String(36), ForeignKey("gateway_keywords.id", ondelete="CASCADE"), nullable=False)
    detection_type = Column(String(16), nullable=False)  # "exact" | "semantic"
    intercepted = Column(Integer, nullable=False, default=0)
    source = Column(String(32), nullable=False, default="unknown")
    matched_text = Column(Text, default="")
    context_excerpt = Column(Text, default="")
    user_id = Column(String(36), nullable=True)
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    keyword = relationship("GatewayKeyword", back_populates="detections")

